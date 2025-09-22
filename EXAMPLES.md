# FreshBooks MCP Server Usage Examples

This document provides comprehensive examples of how to use the FreshBooks MCP Server for inventory management.

## Authentication Examples

### 1. Initial Setup and Authentication

```bash
# Step 1: Get the authorization URL
mcp call get_authorization_url

# Step 2: Visit the URL, authorize, and get the authorization code
# Step 3: Exchange the code for tokens
mcp call exchange_authorization_code '{"authorization_code": "your_authorization_code_here"}'

# Step 4: Refresh tokens when needed
mcp call refresh_tokens
```

## Inventory Management Examples

### 2. Creating Items

#### Create a basic item
```bash
mcp call create_item '{
  "item_data": {
    "name": "Wireless Mouse",
    "description": "Ergonomic wireless mouse with USB receiver"
  }
}'
```

#### Create a complete item with all details
```bash
mcp call create_item '{
  "item_data": {
    "name": "Premium Laptop Stand",
    "description": "Adjustable aluminum laptop stand with cooling vents",
    "sku": "LPS-001",
    "inventory": "50",
    "qty": "1",
    "unit_cost": {
      "amount": "89.99",
      "code": "USD"
    }
  }
}'
```

### 3. Retrieving Items

#### List all items
```bash
mcp call list_items
```

#### List items with pagination
```bash
mcp call list_items '{
  "page": 2,
  "per_page": 10
}'
```

#### List items with filters
```bash
mcp call list_items '{
  "filters": {
    "inventory_min": "10",
    "inventory_max": "100",
    "unit_cost_min": 20.0
  }
}'
```

#### Get a specific item by ID
```bash
mcp call get_item '{"item_id": 12345}'
```

### 4. Updating Items

#### Update item details
```bash
mcp call update_item '{
  "item_id": 12345,
  "updates": {
    "name": "Updated Product Name",
    "description": "Updated product description",
    "unit_cost": {
      "amount": "99.99",
      "code": "USD"
    }
  }
}'
```

#### Update only inventory count
```bash
mcp call update_inventory_count '{
  "item_id": 12345,
  "new_count": "75"
}'
```

### 5. Searching Items

#### Search by SKU
```bash
mcp call search_items_by_sku '{"sku": "LPS-001"}'
```

#### Search by description
```bash
mcp call search_items_by_description '{"description": "laptop"}'
```

#### Find low inventory items
```bash
mcp call get_low_inventory_items '{"threshold": 20.0}'
```

### 6. Bulk Operations

#### Bulk update inventory counts
```bash
mcp call bulk_update_inventory '{
  "updates": [
    {"item_id": 12345, "inventory": "80"},
    {"item_id": 12346, "inventory": "45"},
    {"item_id": 12347, "inventory": "120"}
  ]
}'
```

### 7. Item Lifecycle Management

#### Archive an item
```bash
mcp call archive_item '{"item_id": 12345}'
```

#### Delete an item
```bash
mcp call delete_item '{"item_id": 12345}'
```

#### Restore a deleted/archived item
```bash
mcp call restore_item '{"item_id": 12345}'
```

## Advanced Filtering Examples

### 8. Complex Filtering Scenarios

#### Find items updated in the last month with low inventory
```bash
mcp call list_items '{
  "filters": {
    "updated_min": "2024-08-01",
    "inventory_max": "25"
  }
}'
```

#### Find expensive items with high inventory
```bash
mcp call list_items '{
  "filters": {
    "unit_cost_min": 100.0,
    "inventory_min": "50"
  }
}'
```

#### Search for specific SKUs
```bash
mcp call list_items '{
  "filters": {
    "itemids": [12345, 12346, 12347]
  }
}'
```

## Error Handling Examples

### 9. Common Error Scenarios

#### Invalid item ID
```bash
# This will return an error
mcp call get_item '{"item_id": "invalid"}'
```

#### Missing required fields
```bash
# This will return a validation error
mcp call create_item '{
  "item_data": {
    "description": "Missing name field"
  }
}'
```

#### Negative inventory
```bash
# This will return a validation error
mcp call update_inventory_count '{
  "item_id": 12345,
  "new_count": "-10"
}'
```

## Integration Examples

### 10. Common Workflows

#### Inventory Restock Workflow
```bash
# 1. Check low inventory items
mcp call get_low_inventory_items '{"threshold": 10}'

# 2. Update inventory for restocked items
mcp call bulk_update_inventory '{
  "updates": [
    {"item_id": 12345, "inventory": "100"},
    {"item_id": 12346, "inventory": "75"}
  ]
}'
```

#### New Product Setup Workflow
```bash
# 1. Create the new product
mcp call create_item '{
  "item_data": {
    "name": "New Product",
    "sku": "NP-001",
    "description": "Brand new product line",
    "inventory": "0",
    "unit_cost": {"amount": "49.99", "code": "USD"}
  }
}'

# 2. Update inventory when stock arrives
mcp call update_inventory_count '{
  "item_id": 12348,
  "new_count": "50"
}'
```

#### Inventory Audit Workflow
```bash
# 1. List all active items
mcp call list_items

# 2. Check for items with zero inventory
mcp call list_items '{
  "filters": {
    "inventory_max": "0"
  }
}'

# 3. Archive discontinued items
mcp call archive_item '{"item_id": 12349}'
```

## Response Format Examples

### 11. Understanding Responses

#### Successful Item Creation Response
```json
{
  "itemid": 12345,
  "accounting_systemid": "abc123",
  "updated": "2024-09-22 17:30:00",
  "name": "Wireless Mouse",
  "qty": "1",
  "sku": "WM-001",
  "inventory": "100",
  "unit_cost": {
    "amount": "29.99",
    "code": "USD"
  },
  "tax1": 0,
  "vis_state": 0,
  "tax2": 0,
  "id": 12345,
  "description": "Ergonomic wireless mouse"
}
```

#### Error Response Example
```json
{
  "isError": true,
  "error": {
    "type": "ValidationError",
    "message": "Item name cannot be empty",
    "code": "1001",
    "details": {}
  }
}
```

## Tips and Best Practices

### 12. Optimization Tips

1. **Use pagination** for large inventories to avoid timeouts
2. **Batch updates** using `bulk_update_inventory` for efficiency
3. **Filter results** to reduce data transfer and improve performance
4. **Handle errors gracefully** by checking response structure
5. **Use SKUs consistently** for better inventory tracking
6. **Regular token refresh** to maintain authentication
