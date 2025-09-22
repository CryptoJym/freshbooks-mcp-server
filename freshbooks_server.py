#!/usr/bin/env python3
"""
FreshBooks MCP Server

A Model Context Protocol server for managing FreshBooks inventory items.
Provides tools for creating, reading, updating, and deleting inventory items.
"""

import os
import json
import logging
from typing import Any, Dict, List, Optional, Union
from urllib.parse import urlencode, parse_qs, urlparse
import httpx
from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, Field
from dotenv import load_dotenv

# Import error handling utilities
from error_handling import (
    MCPError, ValidationError, APIError, AuthenticationError, RateLimitError,
    validate_item_id, validate_pagination, validate_inventory_count,
    validate_unit_cost, validate_sku, validate_item_name,
    parse_freshbooks_error, handle_http_error, safe_execute, create_error_response
)

# Load environment variables
load_dotenv()

# Configure logging to stderr (required for MCP STDIO servers)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

# Initialize FastMCP server
mcp = FastMCP("freshbooks-inventory")

# FreshBooks API configuration
FRESHBOOKS_AUTH_BASE = "https://auth.freshbooks.com"
FRESHBOOKS_API_BASE = "https://api.freshbooks.com"
USER_AGENT = "FreshBooks-MCP-Server/1.0"

class FreshBooksConfig:
    """Configuration for FreshBooks API access"""
    
    def __init__(self):
        self.client_id = os.getenv("FRESHBOOKS_CLIENT_ID")
        self.client_secret = os.getenv("FRESHBOOKS_CLIENT_SECRET")
        self.redirect_uri = os.getenv("FRESHBOOKS_REDIRECT_URI", "http://localhost:8080/callback")
        self.access_token = os.getenv("FRESHBOOKS_ACCESS_TOKEN")
        self.refresh_token = os.getenv("FRESHBOOKS_REFRESH_TOKEN")
        self.account_id = os.getenv("FRESHBOOKS_ACCOUNT_ID")
        
        if not all([self.client_id, self.client_secret]):
            raise ValueError("FRESHBOOKS_CLIENT_ID and FRESHBOOKS_CLIENT_SECRET must be set")

class FreshBooksClient:
    """Client for interacting with the FreshBooks API"""
    
    def __init__(self, config: FreshBooksConfig):
        self.config = config
        self.session = httpx.AsyncClient(
            timeout=30.0,
            headers={"User-Agent": USER_AGENT}
        )
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.session.aclose()
    
    def get_authorization_url(self, state: Optional[str] = None) -> str:
        """Generate the OAuth authorization URL"""
        params = {
            "response_type": "code",
            "client_id": self.config.client_id,
            "redirect_uri": self.config.redirect_uri,
        }
        if state:
            params["state"] = state
        
        return f"{FRESHBOOKS_AUTH_BASE}/oauth/authorize/?{urlencode(params)}"
    
    async def exchange_code_for_tokens(self, authorization_code: str) -> Dict[str, Any]:
        """Exchange authorization code for access and refresh tokens"""
        data = {
            "grant_type": "authorization_code",
            "client_id": self.config.client_id,
            "client_secret": self.config.client_secret,
            "code": authorization_code,
            "redirect_uri": self.config.redirect_uri,
        }
        
        response = await self.session.post(
            f"{FRESHBOOKS_API_BASE}/auth/oauth/token",
            json=data
        )
        response.raise_for_status()
        return response.json()
    
    async def refresh_access_token(self) -> Dict[str, Any]:
        """Refresh the access token using the refresh token"""
        if not self.config.refresh_token:
            raise ValueError("No refresh token available")
        
        data = {
            "grant_type": "refresh_token",
            "client_id": self.config.client_id,
            "client_secret": self.config.client_secret,
            "refresh_token": self.config.refresh_token,
            "redirect_uri": self.config.redirect_uri,
        }
        
        response = await self.session.post(
            f"{FRESHBOOKS_API_BASE}/auth/oauth/token",
            json=data
        )
        response.raise_for_status()
        return response.json()
    
    async def make_api_request(
        self, 
        method: str, 
        endpoint: str, 
        data: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Make an authenticated request to the FreshBooks API"""
        if not self.config.access_token:
            raise ValueError("No access token available. Please authenticate first.")
        
        if not self.config.account_id:
            raise ValueError("No account ID available. Please set FRESHBOOKS_ACCOUNT_ID.")
        
        url = f"{FRESHBOOKS_API_BASE}/accounting/account/{self.config.account_id}/{endpoint}"
        headers = {
            "Authorization": f"Bearer {self.config.access_token}",
            "Content-Type": "application/json",
        }
        
        try:
            response = await self.session.request(
                method=method,
                url=url,
                headers=headers,
                json=data,
                params=params
            )
            response.raise_for_status()
            return response.json()
        
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 401:
                # Try to refresh the token
                logger.info("Access token expired, attempting to refresh...")
                try:
                    token_data = await self.refresh_access_token()
                    self.config.access_token = token_data.get("access_token")
                    self.config.refresh_token = token_data.get("refresh_token")
                    
                    # Retry the request with new token
                    headers["Authorization"] = f"Bearer {self.config.access_token}"
                    response = await self.session.request(
                        method=method,
                        url=url,
                        headers=headers,
                        json=data,
                        params=params
                    )
                    response.raise_for_status()
                    return response.json()
                
                except Exception as refresh_error:
                    logger.error(f"Failed to refresh token: {refresh_error}")
                    raise AuthenticationError("Authentication failed. Please re-authenticate.")
            
            # Handle other HTTP errors
            try:
                error_response = e.response.json()
                if "response" in error_response and "errors" in error_response["response"]:
                    # Parse FreshBooks-specific errors
                    raise parse_freshbooks_error(error_response)
                else:
                    # Generic HTTP error
                    raise handle_http_error(e.response.status_code, e.response.text)
            except (ValueError, KeyError):
                # Failed to parse JSON response
                raise handle_http_error(e.response.status_code, e.response.text)
        
        except httpx.RequestError as e:
            logger.error(f"Request error: {e}")
            raise APIError(f"Network error: {str(e)}")
        
        except Exception as e:
            logger.error(f"Unexpected error: {e}")
            raise APIError(f"Unexpected error: {str(e)}")

# Global configuration and client
try:
    config = FreshBooksConfig()
except ValueError as e:
    # Allow import without configuration for testing
    logger.warning(f"Configuration error: {e}")
    config = None

# Authentication tools
@mcp.tool()
async def get_authorization_url(state: Optional[str] = None) -> str:
    """
    Get the FreshBooks OAuth authorization URL.
    
    Args:
        state: Optional state parameter for OAuth flow
        
    Returns:
        The authorization URL that users should visit to grant access
    """
    if config is None:
        raise AuthenticationError("Server not configured. Please set FRESHBOOKS_CLIENT_ID and FRESHBOOKS_CLIENT_SECRET.")
    
    async with FreshBooksClient(config) as client:
        return client.get_authorization_url(state)

@mcp.tool()
async def exchange_authorization_code(authorization_code: str) -> Dict[str, Any]:
    """
    Exchange an authorization code for access and refresh tokens.
    
    Args:
        authorization_code: The authorization code received from FreshBooks
        
    Returns:
        Token information including access_token and refresh_token
    """
    async with FreshBooksClient(config) as client:
        token_data = await client.exchange_code_for_tokens(authorization_code)
        
        # Update the global config with new tokens
        config.access_token = token_data.get("access_token")
        config.refresh_token = token_data.get("refresh_token")
        
        return {
            "access_token": token_data.get("access_token"),
            "refresh_token": token_data.get("refresh_token"),
            "token_type": token_data.get("token_type"),
            "expires_in": token_data.get("expires_in"),
            "message": "Tokens obtained successfully. Set FRESHBOOKS_ACCESS_TOKEN and FRESHBOOKS_REFRESH_TOKEN environment variables."
        }

@mcp.tool()
async def refresh_tokens() -> Dict[str, Any]:
    """
    Refresh the access token using the refresh token.
    
    Returns:
        New token information
    """
    async with FreshBooksClient(config) as client:
        token_data = await client.refresh_access_token()
        
        # Update the global config with new tokens
        config.access_token = token_data.get("access_token")
        config.refresh_token = token_data.get("refresh_token")
        
        return {
            "access_token": token_data.get("access_token"),
            "refresh_token": token_data.get("refresh_token"),
            "token_type": token_data.get("token_type"),
            "expires_in": token_data.get("expires_in"),
            "message": "Tokens refreshed successfully."
        }

if __name__ == "__main__":
    # Run the MCP server
    mcp.run(transport="stdio")


# Data models for type safety
class ItemFilter(BaseModel):
    """Filters for listing items"""
    itemid: Optional[int] = None
    sku: Optional[str] = None
    description: Optional[str] = None
    unit_cost_min: Optional[float] = None
    unit_cost_max: Optional[float] = None
    inventory_min: Optional[float] = None
    inventory_max: Optional[float] = None
    updated_min: Optional[str] = None  # YYYY-MM-DD format
    updated_max: Optional[str] = None  # YYYY-MM-DD format
    qty_min: Optional[float] = None
    qty_max: Optional[float] = None

class UnitCost(BaseModel):
    """Unit cost structure"""
    amount: str
    code: str = "USD"

class ItemCreate(BaseModel):
    """Data for creating a new item"""
    name: str = Field(..., description="Descriptive name of the item")
    description: Optional[str] = Field(None, description="Detailed description of the item")
    sku: Optional[str] = Field(None, description="Stock Keeping Unit identifier")
    inventory: Optional[str] = Field(None, description="Initial inventory count as decimal string")
    qty: Optional[str] = Field("1", description="Default quantity as decimal string")
    unit_cost: Optional[UnitCost] = Field(None, description="Unit cost with amount and currency code")
    tax1: Optional[int] = Field(None, description="Primary tax ID")
    tax2: Optional[int] = Field(None, description="Secondary tax ID")

class ItemUpdate(BaseModel):
    """Data for updating an existing item"""
    name: Optional[str] = Field(None, description="Descriptive name of the item")
    description: Optional[str] = Field(None, description="Detailed description of the item")
    sku: Optional[str] = Field(None, description="Stock Keeping Unit identifier")
    inventory: Optional[str] = Field(None, description="Inventory count as decimal string")
    qty: Optional[str] = Field(None, description="Quantity as decimal string")
    unit_cost: Optional[UnitCost] = Field(None, description="Unit cost with amount and currency code")
    tax1: Optional[int] = Field(None, description="Primary tax ID")
    tax2: Optional[int] = Field(None, description="Secondary tax ID")

# Inventory management tools
@mcp.tool()
async def list_items(
    filters: Optional[Dict[str, Any]] = None,
    page: int = 1,
    per_page: int = 15
) -> Dict[str, Any]:
    """
    List all inventory items with optional filtering.
    
    Args:
        filters: Optional filters to apply (itemid, sku, description, cost ranges, etc.)
        page: Page number for pagination (default: 1)
        per_page: Number of items per page (default: 15, max: 100)
        
    Returns:
        List of items with pagination information
    """
    async with FreshBooksClient(config) as client:
        params = {"page": page, "per_page": min(per_page, 100)}
        
        # Add filters to params if provided
        if filters:
            for key, value in filters.items():
                if value is not None:
                    params[key] = value
        
        response = await client.make_api_request("GET", "items/items", params=params)
        return response.get("response", {}).get("result", {})

@mcp.tool()
async def get_item(item_id: int) -> Dict[str, Any]:
    """
    Get a single inventory item by ID.
    
    Args:
        item_id: The unique identifier of the item
        
    Returns:
        The item details
    """
    async with FreshBooksClient(config) as client:
        response = await client.make_api_request("GET", f"items/items/{item_id}")
        return response.get("response", {}).get("result", {}).get("item", {})

@mcp.tool()
async def create_item(item_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Create a new inventory item.
    
    Args:
        item_data: Item details including name (required), description, sku, inventory, etc.
        
    Returns:
        The created item details
    """
    # Validate the input data
    try:
        validated_data = ItemCreate(**item_data)
    except Exception as e:
        raise ValueError(f"Invalid item data: {e}")
    
    async with FreshBooksClient(config) as client:
        # Convert to dict and remove None values
        payload = {"item": {k: v for k, v in validated_data.model_dump().items() if v is not None}}
        
        response = await client.make_api_request("POST", "items/items", data=payload)
        return response.get("response", {}).get("result", {}).get("item", {})

@mcp.tool()
async def update_item(item_id: int, updates: Dict[str, Any]) -> Dict[str, Any]:
    """
    Update an existing inventory item.
    
    Args:
        item_id: The unique identifier of the item to update
        updates: Fields to update (name, description, sku, inventory, etc.)
        
    Returns:
        The updated item details
    """
    # Validate the update data
    try:
        validated_updates = ItemUpdate(**updates)
    except Exception as e:
        raise ValueError(f"Invalid update data: {e}")
    
    async with FreshBooksClient(config) as client:
        # Convert to dict and remove None values
        payload = {"item": {k: v for k, v in validated_updates.model_dump().items() if v is not None}}
        
        response = await client.make_api_request("PUT", f"items/items/{item_id}", data=payload)
        return response.get("response", {}).get("result", {}).get("item", {})

@mcp.tool()
async def delete_item(item_id: int) -> Dict[str, str]:
    """
    Delete an inventory item (sets vis_state to 1).
    
    Args:
        item_id: The unique identifier of the item to delete
        
    Returns:
        Success message
    """
    async with FreshBooksClient(config) as client:
        payload = {"item": {"vis_state": 1}}
        
        await client.make_api_request("PUT", f"items/items/{item_id}", data=payload)
        return {"message": f"Item {item_id} has been successfully deleted"}

@mcp.tool()
async def archive_item(item_id: int) -> Dict[str, str]:
    """
    Archive an inventory item (sets vis_state to 2).
    
    Args:
        item_id: The unique identifier of the item to archive
        
    Returns:
        Success message
    """
    async with FreshBooksClient(config) as client:
        payload = {"item": {"vis_state": 2}}
        
        await client.make_api_request("PUT", f"items/items/{item_id}", data=payload)
        return {"message": f"Item {item_id} has been successfully archived"}

@mcp.tool()
async def restore_item(item_id: int) -> Dict[str, str]:
    """
    Restore a deleted or archived inventory item (sets vis_state to 0).
    
    Args:
        item_id: The unique identifier of the item to restore
        
    Returns:
        Success message
    """
    async with FreshBooksClient(config) as client:
        payload = {"item": {"vis_state": 0}}
        
        await client.make_api_request("PUT", f"items/items/{item_id}", data=payload)
        return {"message": f"Item {item_id} has been successfully restored"}

@mcp.tool()
async def search_items_by_sku(sku: str) -> Dict[str, Any]:
    """
    Search for items by SKU (exact match).
    
    Args:
        sku: The SKU to search for
        
    Returns:
        List of items matching the SKU
    """
    async with FreshBooksClient(config) as client:
        params = {"sku": sku}
        response = await client.make_api_request("GET", "items/items", params=params)
        return response.get("response", {}).get("result", {})

@mcp.tool()
async def search_items_by_description(description: str) -> Dict[str, Any]:
    """
    Search for items by description (partial match).
    
    Args:
        description: Text to search for in item descriptions
        
    Returns:
        List of items with descriptions containing the search text
    """
    async with FreshBooksClient(config) as client:
        params = {"description": description}
        response = await client.make_api_request("GET", "items/items", params=params)
        return response.get("response", {}).get("result", {})

@mcp.tool()
async def get_low_inventory_items(threshold: float = 10.0) -> Dict[str, Any]:
    """
    Get items with inventory below a specified threshold.
    
    Args:
        threshold: Inventory level threshold (default: 10.0)
        
    Returns:
        List of items with low inventory
    """
    async with FreshBooksClient(config) as client:
        params = {"inventory_max": str(threshold)}
        response = await client.make_api_request("GET", "items/items", params=params)
        return response.get("response", {}).get("result", {})

@mcp.tool()
async def update_inventory_count(item_id: int, new_count: str) -> Dict[str, Any]:
    """
    Update the inventory count for a specific item.
    
    Args:
        item_id: The unique identifier of the item
        new_count: The new inventory count as a decimal string
        
    Returns:
        The updated item details
    """
    async with FreshBooksClient(config) as client:
        payload = {"item": {"inventory": new_count}}
        
        response = await client.make_api_request("PUT", f"items/items/{item_id}", data=payload)
        return response.get("response", {}).get("result", {}).get("item", {})

@mcp.tool()
async def bulk_update_inventory(updates: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Update inventory counts for multiple items.
    
    Args:
        updates: List of updates, each containing 'item_id' and 'inventory' fields
        
    Returns:
        Summary of update results
    """
    results = {"successful": [], "failed": []}
    
    async with FreshBooksClient(config) as client:
        for update in updates:
            try:
                item_id = update.get("item_id")
                inventory = update.get("inventory")
                
                if not item_id or inventory is None:
                    results["failed"].append({
                        "item_id": item_id,
                        "error": "Missing item_id or inventory value"
                    })
                    continue
                
                payload = {"item": {"inventory": str(inventory)}}
                response = await client.make_api_request("PUT", f"items/items/{item_id}", data=payload)
                
                results["successful"].append({
                    "item_id": item_id,
                    "new_inventory": inventory
                })
                
            except Exception as e:
                results["failed"].append({
                    "item_id": update.get("item_id"),
                    "error": str(e)
                })
    
    return {
        "summary": f"Updated {len(results['successful'])} items successfully, {len(results['failed'])} failed",
        "results": results
    }
