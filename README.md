# Lab Inventory System

A web-based inventory management system for laboratory environments. Track products, packages, lot numbers, expiration dates, and handle checkouts with barcode scanning support.

## Screenshots

![Dashboard](screenshots/Lab%20Sys%201.png)
*Dashboard with inventory overview and alerts*

![Stock Page](screenshots/Lab%20Sys%202.png)
*Stock management page*

![Check Out](screenshots/Lab%20Sys%203.png)
*Check out interface*

![Check In](screenshots/Lab%20Sys%204.png)
*Check in interface*

## Features

- Product and package management
- Lot tracking with expiration dates
- Barcode generation and scanning
- Low stock notifications
- Stability and expiration tracking
- User authentication
- Email notifications
- PDF label generation

## Tech Stack

- **Backend**: FastAPI + SQLAlchemy
- **Database**: SQLite
- **Frontend**: Jinja2 templates + TailwindCSS
- **Auth**: JWT tokens

## Setup

### Local Development

1. Clone the repo and install dependencies:
```bash
pip install -r requirements.txt
npm install
```

2. Set up your environment variables in `.env`:
```
SECRET_KEY=your-secret-key
DATABASE_URL=sqlite:///./dev.db
```

3. Run database migrations:
```bash
alembic upgrade head
```

4. Start the CSS build process:
```bash
npm run dev:css
```

5. Run the application:
```bash
uvicorn app.main:app --reload
```

Visit `http://localhost:8000`

### Docker

```bash
docker-compose up
```

## Testing

```bash
pytest
pytest --cov=app tests/
```

## Database Migrations

Create a new migration:
```bash
alembic revision --autogenerate -m "description"
```

Apply migrations:
```bash
alembic upgrade head
```

## License

MIT