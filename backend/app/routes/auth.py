from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Farmer
from app.schemas import (
    FarmerRegister,
    FarmerLogin,
    FarmerInfo,
    TokenResponse
)
from app.security import (
    hash_password,
    verify_password,
    create_access_token
)

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)


# --------------------------------
# FARMER REGISTRATION
# --------------------------------

@router.post(
    "/register",
    response_model=FarmerInfo,
    status_code=status.HTTP_201_CREATED
)
def register_farmer(
    data: FarmerRegister,
    db: Session = Depends(get_db)
):
    data.email = data.email.strip().lower()
    # Check whether email already exists
    existing_email = db.query(Farmer).filter(
        Farmer.email == data.email
    ).first()

    if existing_email:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists."
        )

    # Check whether phone number already exists
    existing_phone = db.query(Farmer).filter(
        Farmer.phone == data.phone
    ).first()

    if existing_phone:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this phone number already exists."
        )

    # Hash the password before storing it
    hashed_password = hash_password(data.password)

    farmer = Farmer(
        name=data.name,
        phone=data.phone,
        email=data.email,
        hashed_password=hashed_password
    )

    try:
        db.add(farmer)
        db.commit()
        db.refresh(farmer)

    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email or phone already registered.")
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create farmer account."
        )

    return farmer


# --------------------------------
# FARMER LOGIN
# --------------------------------

@router.post(
    "/login",
    response_model=TokenResponse
)
def login_farmer(
    data: FarmerLogin,
    db: Session = Depends(get_db)
):
    data.email = data.email.strip().lower()
    # Find farmer using email
    farmer = db.query(Farmer).filter(
        Farmer.email == data.email
    ).first()

    # Verify email and password
    if (
        not farmer
        or not farmer.hashed_password
        or not verify_password(
            data.password,
            farmer.hashed_password
        )
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password."
        )

    # Generate JWT access token
    access_token = create_access_token(farmer.id)

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "farmer": farmer
    }