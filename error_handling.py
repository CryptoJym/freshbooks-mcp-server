"""
Error handling and validation utilities for FreshBooks MCP Server
"""

import logging
from typing import Any, Dict, Optional
from enum import Enum

logger = logging.getLogger(__name__)

class FreshBooksErrorCode(Enum):
    """FreshBooks API error codes"""
    CONFLICT = 409
    FRESH_ALCHEMY_UNEXPECTED = 500
    REQUIRED_FIELD = 1001
    ACCESS_DENIED = 1003
    INVALID_VALUE = 1004
    PARSE_ERROR = 1005
    MAPPING_ERROR = 1006
    INACTIVE_ACCOUNT_ERROR = 1042
    DATE_RANGE_BACKWARDS_ERROR = 1007
    DATE_RANGE_REQUIRED_ERROR = 1008
    DELETED_RESOURCE = 1011
    UNKNOWN_RESOURCE = 1012
    INVALID_PER_PAGE = 1013
    INVALID_PAGE = 1014
    MAX_LENGTH_EXCEEDED = 1017
    INVALID_PERCENT_VALUE = 1018
    ITEM_DUPLICATE_TAX = 1019
    INVALID_NEGATIVE_VALUE = 1025
    DUPLICATE_TAX = 1026
    INVALID_CHARACTER = 1027

class MCPError(Exception):
    """Base exception for MCP server errors"""
    
    def __init__(self, message: str, error_code: Optional[str] = None, details: Optional[Dict[str, Any]] = None):
        self.message = message
        self.error_code = error_code
        self.details = details or {}
        super().__init__(message)

class AuthenticationError(MCPError):
    """Raised when authentication fails"""
    pass

class ValidationError(MCPError):
    """Raised when input validation fails"""
    pass

class APIError(MCPError):
    """Raised when FreshBooks API returns an error"""
    pass

class RateLimitError(MCPError):
    """Raised when rate limit is exceeded"""
    pass

def validate_item_id(item_id: Any) -> int:
    """
    Validate and convert item ID to integer.
    
    Args:
        item_id: The item ID to validate
        
    Returns:
        Validated integer item ID
        
    Raises:
        ValidationError: If item ID is invalid
    """
    try:
        validated_id = int(item_id)
        if validated_id <= 0:
            raise ValidationError("Item ID must be a positive integer")
        return validated_id
    except (ValueError, TypeError):
        raise ValidationError(f"Invalid item ID: {item_id}. Must be a positive integer.")

def validate_pagination(page: Any, per_page: Any) -> tuple[int, int]:
    """
    Validate pagination parameters.
    
    Args:
        page: Page number
        per_page: Items per page
        
    Returns:
        Tuple of validated (page, per_page)
        
    Raises:
        ValidationError: If pagination parameters are invalid
    """
    try:
        validated_page = int(page)
        validated_per_page = int(per_page)
        
        if validated_page < 1:
            raise ValidationError("Page number must be 1 or greater")
        
        if validated_per_page < 1 or validated_per_page > 100:
            raise ValidationError("Items per page must be between 1 and 100")
        
        return validated_page, validated_per_page
    
    except (ValueError, TypeError):
        raise ValidationError("Page and per_page must be valid integers")

def validate_inventory_count(inventory: Any) -> str:
    """
    Validate inventory count as decimal string.
    
    Args:
        inventory: Inventory count to validate
        
    Returns:
        Validated inventory count as string
        
    Raises:
        ValidationError: If inventory count is invalid
    """
    try:
        # Convert to float to validate it's a valid number
        float_value = float(inventory)
        
        if float_value < 0:
            raise ValidationError("Inventory count cannot be negative")
        
        # Return as string (FreshBooks expects decimal strings)
        return str(inventory)
    
    except (ValueError, TypeError):
        raise ValidationError(f"Invalid inventory count: {inventory}. Must be a valid decimal number.")

def validate_unit_cost(unit_cost: Dict[str, Any]) -> Dict[str, str]:
    """
    Validate unit cost structure.
    
    Args:
        unit_cost: Unit cost dictionary with amount and code
        
    Returns:
        Validated unit cost dictionary
        
    Raises:
        ValidationError: If unit cost is invalid
    """
    if not isinstance(unit_cost, dict):
        raise ValidationError("Unit cost must be a dictionary with 'amount' and 'code' fields")
    
    amount = unit_cost.get("amount")
    code = unit_cost.get("code", "USD")
    
    # Validate amount
    try:
        float_amount = float(amount)
        if float_amount < 0:
            raise ValidationError("Unit cost amount cannot be negative")
    except (ValueError, TypeError):
        raise ValidationError(f"Invalid unit cost amount: {amount}. Must be a valid decimal number.")
    
    # Validate currency code
    if not isinstance(code, str) or len(code) != 3:
        raise ValidationError(f"Invalid currency code: {code}. Must be a 3-letter currency code.")
    
    return {"amount": str(amount), "code": code.upper()}

def validate_sku(sku: Any) -> str:
    """
    Validate SKU format.
    
    Args:
        sku: SKU to validate
        
    Returns:
        Validated SKU string
        
    Raises:
        ValidationError: If SKU is invalid
    """
    if not isinstance(sku, str):
        raise ValidationError("SKU must be a string")
    
    if len(sku.strip()) == 0:
        raise ValidationError("SKU cannot be empty")
    
    if len(sku) > 50:  # Reasonable limit
        raise ValidationError("SKU cannot exceed 50 characters")
    
    return sku.strip()

def validate_item_name(name: Any) -> str:
    """
    Validate item name.
    
    Args:
        name: Item name to validate
        
    Returns:
        Validated item name
        
    Raises:
        ValidationError: If name is invalid
    """
    if not isinstance(name, str):
        raise ValidationError("Item name must be a string")
    
    name = name.strip()
    if len(name) == 0:
        raise ValidationError("Item name cannot be empty")
    
    if len(name) > 100:  # Reasonable limit
        raise ValidationError("Item name cannot exceed 100 characters")
    
    return name

def parse_freshbooks_error(error_response: Dict[str, Any]) -> MCPError:
    """
    Parse FreshBooks API error response and return appropriate exception.
    
    Args:
        error_response: Error response from FreshBooks API
        
    Returns:
        Appropriate MCPError subclass
    """
    try:
        response = error_response.get("response", {})
        errors = response.get("errors", [])
        
        if not errors:
            return APIError("Unknown API error occurred")
        
        error = errors[0]
        error_code = error.get("errno")
        message = error.get("message", "Unknown error")
        field = error.get("field")
        value = error.get("value")
        
        # Build detailed error message
        detailed_message = message
        if field:
            detailed_message += f" (Field: {field})"
        if value:
            detailed_message += f" (Value: {value})"
        
        # Map to specific error types
        if error_code == FreshBooksErrorCode.ACCESS_DENIED.value:
            return AuthenticationError(detailed_message, str(error_code))
        elif error_code in [
            FreshBooksErrorCode.REQUIRED_FIELD.value,
            FreshBooksErrorCode.INVALID_VALUE.value,
            FreshBooksErrorCode.PARSE_ERROR.value,
            FreshBooksErrorCode.INVALID_NEGATIVE_VALUE.value,
        ]:
            return ValidationError(detailed_message, str(error_code))
        else:
            return APIError(detailed_message, str(error_code))
    
    except Exception:
        return APIError("Failed to parse error response")

def handle_http_error(status_code: int, response_text: str) -> MCPError:
    """
    Handle HTTP errors and return appropriate exception.
    
    Args:
        status_code: HTTP status code
        response_text: Response text
        
    Returns:
        Appropriate MCPError subclass
    """
    if status_code == 401:
        return AuthenticationError("Authentication failed. Please check your access token.")
    elif status_code == 403:
        return AuthenticationError("Access forbidden. Please check your permissions.")
    elif status_code == 404:
        return APIError("Resource not found.")
    elif status_code == 409:
        return APIError("Resource conflict. The resource is being modified by another request.")
    elif status_code == 429:
        return RateLimitError("Rate limit exceeded. Please wait before making more requests.")
    elif status_code >= 500:
        return APIError(f"Server error ({status_code}). Please try again later.")
    else:
        return APIError(f"HTTP error {status_code}: {response_text}")

def safe_execute(func, *args, **kwargs):
    """
    Safely execute a function and handle common errors.
    
    Args:
        func: Function to execute
        *args: Function arguments
        **kwargs: Function keyword arguments
        
    Returns:
        Function result or raises MCPError
    """
    try:
        return func(*args, **kwargs)
    except MCPError:
        # Re-raise MCP errors as-is
        raise
    except Exception as e:
        logger.error(f"Unexpected error in {func.__name__}: {e}")
        raise APIError(f"Unexpected error: {str(e)}")

def create_error_response(error: MCPError) -> Dict[str, Any]:
    """
    Create a standardized error response for MCP tools.
    
    Args:
        error: The error to format
        
    Returns:
        Formatted error response
    """
    return {
        "isError": True,
        "error": {
            "type": error.__class__.__name__,
            "message": error.message,
            "code": error.error_code,
            "details": error.details
        }
    }
