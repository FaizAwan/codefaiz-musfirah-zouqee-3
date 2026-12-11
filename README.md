# Zouqee Store

Flask + PostgreSQL clothing store with customer, admin, super admin, manager and storekeeper portals.

## Run locally

```bash
pip install -r requirements.txt
export DATABASE_URL="postgresql://user:password@localhost:5432/zouqee"   # optional; SQLite is used if unset
export SECRET_KEY="change-me"
python app.py
```

Open http://127.0.0.1:5000

## Demo accounts

| Role | Email | Password |
|------|-------|----------|
| Customer | customer@gmail.com | customer123 |
| Admin | admin@zouqee.com | admin123 |
| Super Admin | superadmin@zouqee.com | super123 |
| Manager | manager@zouqee.com | manager123 |
| Storekeeper | storekeeper@zouqee.com | store123 |

## Publish

The live site runs with the PostgreSQL database defined in `database/schema.sql` and `database/seed.sql`.
The static preview (`index.html`) shows the storefront without a server.