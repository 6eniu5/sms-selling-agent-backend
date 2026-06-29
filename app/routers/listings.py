"""Read endpoints for listings and their offers (seller/agent visibility)."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlmodel import Session

from .. import crud
from ..db import get_session
from ..schemas import ListingPage, ListingRead, OfferPage, OfferRead

router = APIRouter(prefix="/api/listings", tags=["listings"])


@router.get("", response_model=ListingPage)
def list_listings(
    session: Session = Depends(get_session),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> ListingPage:
    rows, total = crud.list_listings(session, limit=limit, offset=offset)
    return ListingPage(
        items=[ListingRead.model_validate(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{listing_id}", response_model=ListingRead)
def get_listing(listing_id: int, session: Session = Depends(get_session)) -> ListingRead:
    listing = crud.get_listing(session, listing_id)
    if listing is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Listing not found"
        )
    return listing


@router.get("/{listing_id}/offers", response_model=OfferPage)
def list_listing_offers(
    listing_id: int,
    session: Session = Depends(get_session),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> OfferPage:
    if crud.get_listing(session, listing_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Listing not found"
        )
    rows, total = crud.list_offers(session, listing_id=listing_id, limit=limit, offset=offset)
    return OfferPage(
        items=[OfferRead.model_validate(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )
