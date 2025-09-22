# FreshBooks MCP Server API Reference

This document provides detailed information about all available tools in the FreshBooks MCP Server.

## Authentication Tools

### get_authorization_url

**Description:** Get the FreshBooks OAuth authorization URL.

**Parameters:**
- `state` (optional, string): Optional state parameter for OAuth flow

**Returns:** String - The authorization URL that users should visit to grant access

**Example:**
```bash
mcp call get_authorization_url '{"state": "random_state_value"}'
```

### exchange_authorization_code

**Description:** Exchange an authorization code for access and refresh tokens.

**Parameters:**
- `authorization_code` (required, string): The authorization code received from FreshBooks

**Returns:** Object containing token information

**Example:**
```bash
mcp call exchange_authorization_code '{"authorization_code": "your_code_here"}'
```

### refresh_tokens

**Description:** Refresh the access token using the refresh token.

**Parameters:** None

**Returns:** Object containing new token information

**Example:**
```bash
mcp call refresh_tokens
```

## Inventory Management Tools

### list_items

**Description:** List all inventory items with optional filtering.

**Parameters:**
- `filters` (optional, object): Filters to apply
  - `itemid` (integer): Exact item ID match
  - `sku` (string): Exact SKU match
  - `description` (string): Description contains text
  - `unit_cost_min` (float): Minimum unit cost
  - `unit_cost_max` (float): Maximum unit cost
  - `inventory_min` (float): Minimum inventory count
  - `inventory_max` (float): Maximum inventory count
  - `updated_min` (string): Minimum update date (YYYY-MM-DD)
  - `updated_max` (string): Maximum update date (YYYY-MM-DD)
  - `qty_min` (float): Minimum quantity
  - `qty_max` (float): Maximum quantity
- `page` (optional, integer): Page number for pagination (default: 1)
- `per_page` (optional, integer): Items per page (default: 15, max: 100)

**Returns:** Object containing list of items and pagination information

**Example:**
```bash
mcp call list_items '{
  "filters": {"inventory_min": "10"},
  "page": 1,
  "per_page": 20
}'
```

### get_item

**Description:** Get a single inventory item by ID.

**Parameters:**
- `item_id` (required, integer): The unique identifier of the item

**Returns:** Object containing item details

**Example:**
```bash
mcp call get_item '{"item_id": 12345}'
```

### create_item

**Description:** Create a new inventory item.

**Parameters:**
- `item_data` (required, object): Item details
  - `name` (required, string): Descriptive name of the item
  - `description` (optional, string): Detailed description
  - `sku` (optional, string): Stock Keeping Unit identifier
  - `inventory` (optional, string): Initial inventory count as decimal string
  - `qty` (optional, string): Default quantity as decimal string
  - `unit_cost` (optional, object): Unit cost information
    - `amount` (required, string): Cost amount as decimal string
    - `code` (optional, string): Currency code (default: "USD")
  - `tax1` (optional, integer): Primary tax ID
  - `tax2` (optional, integer): Secondary tax ID

**Returns:** Object containing the created item details

**Example:**
```bash
mcp call create_item '{
  "item_data": {
    "name": "Wireless Mouse",
    "sku": "WM-001",
    "inventory": "100",
    "unit_cost": {"amount": "29.99", "code": "USD"}
  }
}'
```

### update_item

**Description:** Update an existing inventory item.

**Parameters:**
- `item_id` (required, integer): The unique identifier of the item to update
- `updates` (required, object): Fields to update (same structure as create_item)

**Returns:** Object containing the updated item details

**Example:**
```bash
mcp call update_item '{
  "item_id": 12345,
  "updates": {
    "name": "Updated Mouse",
    "inventory": "85"
  }
}'
```

### delete_item

**Description:** Delete an inventory item (sets vis_state to 1).

**Parameters:**
- `item_id` (required, integer): The unique identifier of the item to delete

**Returns:** Object containing success message

**Example:**
```bash
mcp call delete_item '{"item_id": 12345}'
```

### archive_item

**Description:** Archive an inventory item (sets vis_state to 2).

**Parameters:**
- `item_id` (required, integer): The unique identifier of the item to archive

**Returns:** Object containing success message

**Example:**
```bash
mcp call archive_item '{"item_id": 12345}'
```

### restore_item

**Description:** Restore a deleted or archived inventory item (sets vis_state to 0).

**Parameters:**
- `item_id` (required, integer): The unique identifier of the item to restore

**Returns:** Object containing success message

**Example:**
```bash
mcp call restore_item '{"item_id": 12345}'
```

## Search Tools

### search_items_by_sku

**Description:** Search for items by SKU (exact match).

**Parameters:**
- `sku` (required, string): The SKU to search for

**Returns:** Object containing list of items matching the SKU

**Example:**
```bash
mcp call search_items_by_sku '{"sku": "WM-001"}'
```

### search_items_by_description

**Description:** Search for items by description (partial match).

**Parameters:**
- `description` (required, string): Text to search for in item descriptions

**Returns:** Object containing list of items with descriptions containing the search text

**Example:**
```bash
mcp call search_items_by_description '{"description": "wireless"}'
```

### get_low_inventory_items

**Description:** Get items with inventory below a specified threshold.

**Parameters:**
- `threshold` (optional, float): Inventory level threshold (default: 10.0)

**Returns:** Object containing list of items with low inventory

**Example:**
```bash
mcp call get_low_inventory_items '{"threshold": 20.0}'
```

## Inventory Update Tools

### update_inventory_count

**Description:** Update the inventory count for a specific item.

**Parameters:**
- `item_id` (required, integer): The unique identifier of the item
- `new_count` (required, string): The new inventory count as a decimal string

**Returns:** Object containing the updated item details

**Example:**
```bash
mcp call update_inventory_count '{
  "item_id": 12345,
  "new_count": "75"
}'
```

### bulk_update_inventory

**Description:** Update inventory counts for multiple items.

**Parameters:**
- `updates` (required, array): List of updates
  - Each update object contains:
    - `item_id` (required, integer): Item identifier
    - `inventory` (required, string/number): New inventory count

**Returns:** Object containing summary of update results

**Example:**
```bash
mcp call bulk_update_inventory '{
  "updates": [
    {"item_id": 12345, "inventory": "80"},
    {"item_id": 12346, "inventory": "45"}
  ]
}'
```

## Data Structures

### Item Object

```json
{
  "id": 12345,
  "itemid": 12345,
  "accounting_systemid": "abc123",
  "name": "Product Name",
  "description": "Product description",
  "sku": "SKU-001",
  "inventory": "100.00",
  "qty": "1.00",
  "unit_cost": {
    "amount": "29.99",
    "code": "USD"
  },
  "tax1": 0,
  "tax2": 0,
  "updated": "2024-09-22 17:30:00",
  "vis_state": 0
}
```

### Error Response

```json
{
  "isError": true,
  "error": {
    "type": "ValidationError",
    "message": "Detailed error message",
    "code": "1001",
    "details": {}
  }
}
```

## Error Codes

| Code | Type | Description |
|------|------|-------------|
| 401 | AuthenticationError | Invalid or expired access token |
| 403 | AuthenticationError | Access forbidden |
| 404 | APIError | Resource not found |
| 409 | APIError | Resource conflict |
| 429 | RateLimitError | Rate limit exceeded |
| 1001 | ValidationError | Required field missing |
| 1003 | AuthenticationError | Access denied |
| 1004 | ValidationError | Invalid value |
| 1012 | APIError | Unknown resource |

## Rate Limiting

The FreshBooks API has the following rate limits:
- No daily limit on API requests
- Burst requests are rate-limited
- HTTP 429 status code indicates rate limit exceeded
- Implement exponential backoff when rate limited

## Best Practices

1. **Authentication:** Always check token expiration and refresh when needed
2. **Error Handling:** Implement proper error handling for all API calls
3. **Pagination:** Use pagination for large datasets
4. **Validation:** Validate input data before making API calls
5. **Rate Limiting:** Implement rate limiting and retry logic
6. **Logging:** Log API calls for debugging and monitoring
