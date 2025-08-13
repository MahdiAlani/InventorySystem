from enum import Enum


class UserRole(str, Enum):
    admin = "admin"
    user  = "user"

class TxType(str, Enum):
    check_in  = "check_in"
    check_out = "check_out"
    adjust    = "adjust"

class TransactionStatus(str, Enum):
    pending = "pending"
    completed = "completed"
    cancelled = "cancelled"
    timeout   = "timeout"
    reverted  = "reverted"

class PackageStatus(str, Enum):
    stock   = "stock"
    expired = "expired"
