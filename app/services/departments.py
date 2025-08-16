from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.db.sqlite import get_db
from app.models.department import Department
from app.schemas.department import DepartmentCreate, DepartmentUpdate
from sqlalchemy.exc import IntegrityError


def list_departments(db: Session = Depends(get_db)):
    """List departments."""
    query = db.query(Department)
    return query.order_by(Department.name).all()


def get_department_by_id(department_id: int, db: Session = Depends(get_db)) -> Department | None:
    """Get a department by ID."""
    return db.query(Department).filter(Department.id == department_id).first()


def _normalize_name(name: str) -> str:
    # Collapse whitespace and title-case for consistency
    return " ".join(name.split()).strip()


def _normalize_emails(emails: list[str]) -> list[str]:
    # Lowercase, strip, and dedupe while preserving order
    seen: set[str] = set()
    normalized: list[str] = []
    for e in emails:
        candidate = e.strip().lower()
        if not candidate:
            continue
        if candidate not in seen:
            seen.add(candidate)
            normalized.append(candidate)
    return normalized


def create_department(data: DepartmentCreate, db: Session = Depends(get_db)):
    """Create a new department."""

    normalized_name = _normalize_name(data.name)
    normalized_emails = _normalize_emails(data.email_list or [])

    # Case-insensitive uniqueness by name
    existing = (
        db.query(Department)
        .filter(Department.name.ilike(normalized_name))
        .first()
    )
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Department already exists")

    department = Department(name=normalized_name, email_list=normalized_emails)
    db.add(department)
    try:
        db.commit()
        db.refresh(department)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department already exists",
        )
    return department


def update_department(department_id: int, data: DepartmentUpdate, db: Session = Depends(get_db)):
    """Update an existing department by ID."""

    department: Department | None = db.get(Department, department_id)
    if not department:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")

    update_fields = data.model_dump(exclude_unset=True)

    # Normalize incoming values
    if "name" in update_fields and update_fields["name"] is not None:
        update_fields["name"] = _normalize_name(update_fields["name"])
    if "email_list" in update_fields and update_fields["email_list"] is not None:
        update_fields["email_list"] = _normalize_emails(update_fields["email_list"])

    # If updating name, ensure case-insensitive uniqueness
    new_name = update_fields.get("name")
    if new_name and new_name != department.name:
        exists = (
            db.query(Department)
            .filter(Department.name.ilike(new_name), Department.id != department_id)
            .first()
        )
        if exists:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Department name already exists")

    for field, value in update_fields.items():
        setattr(department, field, value)

    db.add(department)
    try:
        db.commit()
        db.refresh(department)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department name already exists",
        )
    return department


def delete_department(department_id: int, db: Session = Depends(get_db)):
    """Delete a department."""
    department: Department | None = db.get(Department, department_id)
    if not department:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")

    db.delete(department)
    db.commit()
    return {"message": "Department deleted successfully"}


