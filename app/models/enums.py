from enum import Enum


class UserRole(str, Enum):
    admin = "admin"
    user  = "user"


class LotStatus(str, Enum):
    stock   = "stock"
    expired = "expired"


class TxType(str, Enum):
    check_in  = "check_in"
    check_out = "check_out"
    adjust    = "adjust"
