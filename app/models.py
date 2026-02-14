"""
Pydantic models for request/response validation
"""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import date


# ============== Domain Models ==============

class DomainBase(BaseModel):
    """Base domain model"""
    full_domain: str
    domain_name: str
    extension: str
    length: int
    has_numbers: bool = False
    has_hyphens: bool = False
    is_clean: bool = True
    date_added: date


class DomainResponse(DomainBase):
    """Domain response with ID"""
    id: int

    class Config:
        from_attributes = True


class DomainListResponse(BaseModel):
    """Paginated domain list response"""
    success: bool = True
    data: dict


# ============== Search/Filter Models ==============

class SearchFilters(BaseModel):
    """Search filters model"""
    search: Optional[str] = None
    extensions: Optional[str] = None  # Comma-separated: ".com,.net"
    date_from: Optional[date] = None
    date_to: Optional[date] = None
    min_length: Optional[int] = Field(None, ge=1, le=100)
    max_length: Optional[int] = Field(None, ge=1, le=100)
    has_numbers: Optional[bool] = None  # None = don't filter, True = only with numbers, False = only without
    has_hyphens: Optional[bool] = None
    clean_only: bool = True
    sort_by: str = "date_added"  # domain_name, length, date_added, extension
    sort_order: str = "desc"  # asc, desc
    page: int = Field(1, ge=1)
    per_page: int = Field(100, ge=1, le=500)


# ============== Import Models ==============

class ImportResult(BaseModel):
    """Single file import result"""
    filename: str
    date: str
    total_rows: int
    imported: int
    duplicates: int
    blocked_adult: int
    blocked_special: int
    blocked_invalid: int
    status: str  # success, error
    error_message: Optional[str] = None


class ImportResponse(BaseModel):
    """Import response"""
    success: bool
    data: ImportResult


class BulkImportResponse(BaseModel):
    """Bulk import response"""
    success: bool
    data: dict


class DateParseResponse(BaseModel):
    """Date parse response"""
    success: bool
    data: dict


# ============== Stats Models ==============

class StatsResponse(BaseModel):
    """Statistics response"""
    success: bool
    data: dict


class ExtensionItem(BaseModel):
    """Extension count item"""
    extension: str
    count: int


class ExtensionsResponse(BaseModel):
    """Extensions list response"""
    success: bool
    data: List[ExtensionItem]
