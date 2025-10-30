from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.security import require_admin
from app.db.sqlite import get_db
from app.schemas.user import UserCreate, UserRead, UserUpdate
from app.models.enums import UserRole

# Extend update model to include role & password
class UserAdminUpdate(UserUpdate):
    role: UserRole | None = None
    password: str | None = None

from app.schemas.category import CategoryCreate, CategoryRead, CategoryUpdate
from app.schemas.storage_location import (
    StorageLocationCreate,
    StorageLocationRead,
    StorageLocationUpdate,
)
from app.services.users import (
    list_users as list_users_service,
    create_user as create_user_service,
    update_user as update_user_service,
    delete_user as delete_user_service,
)
from app.services.categories import (
    list_categories as list_categories_service,
    create_category as create_category_service,
    update_category as update_category_service,
    delete_category as delete_category_service,
)
from app.services.storage_locations import (
    list_locations as list_locations_service,
    create_location as create_location_service,
    update_location as update_location_service,
    delete_location as delete_location_service,
)
from app.services.uom import (
    list_uoms as list_uoms_service,
    create_uom as create_uom_service,
    update_uom as update_uom_service,
    delete_uom as delete_uom_service,
)
from app.schemas.unit_of_measure import (
    UnitOfMeasureCreate,
    UnitOfMeasureRead,
    UnitOfMeasureUpdate,
)
from app.schemas.department import (
    DepartmentCreate,
    DepartmentRead,
    DepartmentUpdate,
)
from app.services.departments import (
    list_departments as list_departments_service,
    create_department as create_department_service,
    update_department as update_department_service,
    delete_department as delete_department_service,
)

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin)])

# -------------------- Users --------------------

@router.get("/users", response_model=list[UserRead])
def list_users(db: Session = Depends(get_db)):
    return list_users_service(db)


@router.post("/users", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(data: UserCreate, db: Session = Depends(get_db)):
    return create_user_service(data, db)


@router.put("/users/{user_id}", response_model=UserRead)
def update_user(user_id: int, data: UserAdminUpdate, db: Session = Depends(get_db)):
    user, _changed = update_user_service(user_id, data, db)
    return user


@router.delete("/users/{user_id}")
def delete_user(user_id: int, db: Session = Depends(get_db)):
    return delete_user_service(user_id, db)


# -------------------- Categories --------------------

@router.get("/categories", response_model=list[CategoryRead])
def list_categories(db: Session = Depends(get_db)):
    return list_categories_service(db)


@router.post("/categories", response_model=CategoryRead, status_code=status.HTTP_201_CREATED)
def create_category(data: CategoryCreate, db: Session = Depends(get_db)):
    return create_category_service(data, db)


@router.put("/categories/{category_id}", response_model=CategoryRead)
def update_category(category_id: int, data: CategoryUpdate, db: Session = Depends(get_db)):
    return update_category_service(category_id, data, db)


@router.delete("/categories/{category_id}")
def delete_category(category_id: int, db: Session = Depends(get_db)):
    return delete_category_service(category_id, db)


# -------------------- Storage Locations --------------------

@router.get("/locations", response_model=list[StorageLocationRead])
def list_locations(db: Session = Depends(get_db)):
    return list_locations_service(db=db)


@router.post("/locations", response_model=StorageLocationRead, status_code=status.HTTP_201_CREATED)
def create_location(data: StorageLocationCreate, db: Session = Depends(get_db)):
    return create_location_service(data, db)


@router.put("/locations/{location_id}", response_model=StorageLocationRead)
def update_location(location_id: int, data: StorageLocationUpdate, db: Session = Depends(get_db)):
    return update_location_service(location_id, data, db)


@router.delete("/locations/{location_id}")
def delete_location(location_id: int, db: Session = Depends(get_db)):
    return delete_location_service(location_id, db)


# -------------------- Units of Measure --------------------

@router.get("/uoms", response_model=list[UnitOfMeasureRead])
def list_uoms(db: Session = Depends(get_db)):
    return list_uoms_service(db=db)


@router.post("/uoms", response_model=UnitOfMeasureRead, status_code=status.HTTP_201_CREATED)
def create_uom(data: UnitOfMeasureCreate, db: Session = Depends(get_db)):
    return create_uom_service(data, db)


@router.put("/uoms/{uom_id}", response_model=UnitOfMeasureRead)
def update_uom(uom_id: int, data: UnitOfMeasureUpdate, db: Session = Depends(get_db)):
    return update_uom_service(uom_id, data, db)


@router.delete("/uoms/{uom_id}")
def delete_uom(uom_id: int, db: Session = Depends(get_db)):
    return delete_uom_service(uom_id, db) 


# -------------------- Departments --------------------

@router.get("/departments", response_model=list[DepartmentRead])
def list_departments(db: Session = Depends(get_db)):
    return list_departments_service(db)


@router.post("/departments", response_model=DepartmentRead, status_code=status.HTTP_201_CREATED)
def create_department(data: DepartmentCreate, db: Session = Depends(get_db)):
    return create_department_service(data, db)


@router.put("/departments/{department_id}", response_model=DepartmentRead)
def update_department(department_id: int, data: DepartmentUpdate, db: Session = Depends(get_db)):
    return update_department_service(department_id, data, db)


@router.delete("/departments/{department_id}")
def delete_department(department_id: int, db: Session = Depends(get_db)):
    return delete_department_service(department_id, db)