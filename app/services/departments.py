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


def create_department(data: DepartmentCreate, db: Session = Depends(get_db)):
    """Create a new department."""

    # Check if the department already exists by name
    existing = db.query(Department).filter(Department.name == data.name).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Department already exists")

    department = Department(**data.model_dump())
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

    # If updating name, ensure uniqueness
    if data.name and data.name != department.name:
        exists = db.query(Department).filter(Department.name == data.name).first()
        if exists:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Department name already exists")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(department, field, value)

    db.add(department)
    db.commit()
    db.refresh(department)
    return department


def delete_department(department_id: int, db: Session = Depends(get_db)):
    """Delete a department."""
    department: Department | None = db.get(Department, department_id)
    if not department:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")

    db.delete(department)
    db.commit()
    return {"message": "Department deleted successfully"}


