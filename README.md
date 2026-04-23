# erp-custom-backend

FastAPI backend for ERPClaw asset sanitation app — serves REST API endpoints for asset groups, sanitation orders, workstations, and ERPNext integration.

## Tech Stack

- **FastAPI** — async Python web framework
- **SQLAlchemy** — ORM for database operations
- **MariaDB** — custom asset sanitation database
- **ERPNext** — source of truth for BOMs, Work Orders, Assets (via Frappe REST API)

## Architecture

```
ERPNext (Work Order + BOM) → FastAPI → Custom MariaDB
                                      ↓
                            React SPA → nginx → pbapps.duckdns.org
```

## Database

**Custom MariaDB tables:**
- `asset_group` — named groups of physical equipment
- `asset_group_asset` — junction table linking groups to ERPNext assets
- `sanitation_order` — sanitation workflow records
- `workstation` — production line workstations
- `erp_assets` — cached ERPNext asset data

## Key Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/asset-groups` | List asset groups |
| GET | `/api/v1/asset-groups/{id}` | Get group with stats + history |
| GET | `/api/v1/asset-groups/{id}/assets` | Get linked assets via junction table |
| POST | `/api/v1/asset-groups/{id}/assets` | Add assets to group |
| DELETE | `/api/v1/asset-groups/{id}/assets/{erp_asset_id}` | Remove asset from group |
| GET | `/api/v1/sanitation-orders` | List sanitation orders |
| GET | `/api/v1/sanitation-orders/{id}` | Get single order |
| POST | `/api/v1/sanitation-orders/{id}/start` | Start sanitation |
| POST | `/api/v1/sanitation-orders/{id}/complete` | Complete sanitation |
| GET | `/api/v1/stats` | Dashboard statistics |
| GET | `/api/v1/workstations` | List workstations |
| GET | `/api/v1/boms/{name}/items` | Get BOM items with allergen flags |
| GET | `/api/v1/boms/{name}/work-orders` | Get work orders using BOM |
| GET | `/api/v1/work-orders` | List ERPNext work orders |
| GET | `/api/v1/erp-assets` | List cached ERPNext assets |
| GET | `/api/v1/items` | List ERPNext items |

## Auth

Token-based authentication. Login returns a Bearer token used in all requests.

## Related

- Frontend: [asset-sanitation-react](https://github.com/venkat-narasimha/asset-sanitation-react)
