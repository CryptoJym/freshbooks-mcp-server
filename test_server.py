#!/usr/bin/env python3
"""
Test script for FreshBooks MCP Server

This script tests the server functionality without requiring actual FreshBooks credentials.
It validates the tool definitions, error handling, and basic functionality.
"""

import asyncio
import json
import sys
from typing import Any, Dict
from unittest.mock import AsyncMock, patch, MagicMock

# Import the server components
from freshbooks_server import mcp, FreshBooksClient, FreshBooksConfig
from error_handling import (
    validate_item_id, validate_pagination, validate_inventory_count,
    validate_unit_cost, validate_sku, validate_item_name, MCPError,
    ValidationError, APIError, AuthenticationError
)

class TestResults:
    """Track test results"""
    
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.errors = []
    
    def assert_true(self, condition: bool, message: str):
        """Assert that condition is true"""
        if condition:
            self.passed += 1
            print(f"✓ {message}")
        else:
            self.failed += 1
            error_msg = f"✗ {message}"
            self.errors.append(error_msg)
            print(error_msg)
    
    def assert_raises(self, exception_type, func, *args, **kwargs):
        """Assert that function raises specific exception"""
        try:
            func(*args, **kwargs)
            self.failed += 1
            error_msg = f"✗ Expected {exception_type.__name__} but no exception was raised"
            self.errors.append(error_msg)
            print(error_msg)
        except exception_type:
            self.passed += 1
            print(f"✓ Correctly raised {exception_type.__name__}")
        except Exception as e:
            self.failed += 1
            error_msg = f"✗ Expected {exception_type.__name__} but got {type(e).__name__}: {e}"
            self.errors.append(error_msg)
            print(error_msg)
    
    def summary(self):
        """Print test summary"""
        total = self.passed + self.failed
        print(f"\n{'='*50}")
        print(f"Test Results: {self.passed}/{total} passed")
        if self.failed > 0:
            print(f"Failed tests: {self.failed}")
            print("\nErrors:")
            for error in self.errors:
                print(f"  {error}")
        print(f"{'='*50}")
        return self.failed == 0

def test_validation_functions():
    """Test validation functions"""
    print("Testing validation functions...")
    results = TestResults()
    
    # Test validate_item_id
    results.assert_true(validate_item_id(123) == 123, "Valid item ID")
    results.assert_true(validate_item_id("456") == 456, "String item ID conversion")
    results.assert_raises(ValidationError, validate_item_id, -1)
    results.assert_raises(ValidationError, validate_item_id, "invalid")
    results.assert_raises(ValidationError, validate_item_id, None)
    
    # Test validate_pagination
    page, per_page = validate_pagination(1, 15)
    results.assert_true(page == 1 and per_page == 15, "Valid pagination")
    results.assert_raises(ValidationError, validate_pagination, 0, 15)
    results.assert_raises(ValidationError, validate_pagination, 1, 101)
    results.assert_raises(ValidationError, validate_pagination, "invalid", 15)
    
    # Test validate_inventory_count
    results.assert_true(validate_inventory_count(10.5) == "10.5", "Valid inventory count")
    results.assert_true(validate_inventory_count("20") == "20", "String inventory count")
    results.assert_raises(ValidationError, validate_inventory_count, -1)
    results.assert_raises(ValidationError, validate_inventory_count, "invalid")
    
    # Test validate_unit_cost
    valid_cost = validate_unit_cost({"amount": "10.50", "code": "USD"})
    results.assert_true(valid_cost["amount"] == "10.50" and valid_cost["code"] == "USD", "Valid unit cost")
    results.assert_raises(ValidationError, validate_unit_cost, {"amount": "-10"})
    results.assert_raises(ValidationError, validate_unit_cost, {"amount": "invalid"})
    results.assert_raises(ValidationError, validate_unit_cost, {"amount": "10", "code": "INVALID"})
    
    # Test validate_sku
    results.assert_true(validate_sku("SKU123") == "SKU123", "Valid SKU")
    results.assert_true(validate_sku("  SKU123  ") == "SKU123", "SKU with whitespace")
    results.assert_raises(ValidationError, validate_sku, "")
    results.assert_raises(ValidationError, validate_sku, 123)
    results.assert_raises(ValidationError, validate_sku, "x" * 51)
    
    # Test validate_item_name
    results.assert_true(validate_item_name("Test Item") == "Test Item", "Valid item name")
    results.assert_true(validate_item_name("  Test Item  ") == "Test Item", "Item name with whitespace")
    results.assert_raises(ValidationError, validate_item_name, "")
    results.assert_raises(ValidationError, validate_item_name, 123)
    results.assert_raises(ValidationError, validate_item_name, "x" * 101)
    
    return results.summary()

async def test_mcp_tools():
    """Test MCP tool definitions"""
    print("\nTesting MCP tool definitions...")
    results = TestResults()
    
    # Get all tools from the MCP server
    tools = await mcp.list_tools()
    
    expected_tools = [
        "get_authorization_url",
        "exchange_authorization_code", 
        "refresh_tokens",
        "list_items",
        "get_item",
        "create_item",
        "update_item",
        "delete_item",
        "archive_item",
        "restore_item",
        "search_items_by_sku",
        "search_items_by_description",
        "get_low_inventory_items",
        "update_inventory_count",
        "bulk_update_inventory"
    ]
    
    tool_names = [tool.name for tool in tools]
    
    for expected_tool in expected_tools:
        results.assert_true(
            expected_tool in tool_names,
            f"Tool '{expected_tool}' is registered"
        )
    
    # Check that all tools have descriptions
    for tool in tools:
        results.assert_true(
            bool(tool.description),
            f"Tool '{tool.name}' has description"
        )
        
        # Check that tools have input schemas
        results.assert_true(
            bool(tool.inputSchema),
            f"Tool '{tool.name}' has input schema"
        )
    
    return results.summary()

async def test_error_handling():
    """Test error handling with mocked responses"""
    print("\nTesting error handling...")
    results = TestResults()
    
    # Mock configuration
    mock_config = MagicMock()
    mock_config.access_token = "test_token"
    mock_config.account_id = "test_account"
    
    # Test authentication error handling
    with patch('freshbooks_server.config', mock_config):
        with patch('httpx.AsyncClient') as mock_client:
            # Mock 401 response
            mock_response = MagicMock()
            mock_response.status_code = 401
            mock_response.raise_for_status.side_effect = Exception("401 Unauthorized")
            mock_response.json.return_value = {"error": "unauthorized"}
            
            mock_session = AsyncMock()
            mock_session.request.side_effect = Exception("Authentication failed")
            mock_client.return_value.__aenter__.return_value = mock_session
            
            try:
                async with FreshBooksClient(mock_config) as client:
                    await client.make_api_request("GET", "items/items")
                results.assert_true(False, "Should have raised authentication error")
            except Exception as e:
                results.assert_true(
                    "Authentication failed" in str(e) or "access token" in str(e).lower(),
                    "Handles authentication errors"
                )
    
    return results.summary()

def test_configuration():
    """Test configuration handling"""
    print("\nTesting configuration...")
    results = TestResults()
    
    # Test that configuration requires client credentials
    with patch.dict('os.environ', {}, clear=True):
        try:
            FreshBooksConfig()
            results.assert_true(False, "Should require client credentials")
        except ValueError as e:
            results.assert_true(
                "CLIENT_ID" in str(e) and "CLIENT_SECRET" in str(e),
                "Requires client credentials"
            )
    
    # Test valid configuration
    with patch.dict('os.environ', {
        'FRESHBOOKS_CLIENT_ID': 'test_id',
        'FRESHBOOKS_CLIENT_SECRET': 'test_secret'
    }):
        try:
            config = FreshBooksConfig()
            results.assert_true(config.client_id == 'test_id', "Loads client ID")
            results.assert_true(config.client_secret == 'test_secret', "Loads client secret")
        except Exception as e:
            results.assert_true(False, f"Valid config should not raise error: {e}")
    
    return results.summary()

async def main():
    """Run all tests"""
    print("FreshBooks MCP Server Test Suite")
    print("=" * 50)
    
    all_passed = True
    
    # Run validation tests
    if not test_validation_functions():
        all_passed = False
    
    # Run MCP tool tests
    if not await test_mcp_tools():
        all_passed = False
    
    # Run error handling tests
    if not await test_error_handling():
        all_passed = False
    
    # Run configuration tests
    if not test_configuration():
        all_passed = False
    
    print(f"\n{'='*50}")
    if all_passed:
        print("🎉 All tests passed!")
        sys.exit(0)
    else:
        print("❌ Some tests failed!")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())
