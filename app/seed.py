"""Seed the one live auction the POC negotiates over.

Per the interview notes we assume a single auction that *started yesterday and is
live*: an iPhone 15 Pro with a $500 minimum, on a 7-day auction. Idempotent — it
only seeds when there are no listings yet, so restarting the API is safe.
"""

from datetime import timedelta

from sqlmodel import Session, select

from .domain import ListingStatus
from .models import Listing, utcnow

DEMO_TITLE = "iPhone 15 Pro"


def seed_demo_listing(session: Session) -> Listing | None:
    """Create the demo listing if the table is empty. Returns the new listing,
    or None if data already existed."""
    existing = session.exec(select(Listing)).first()
    if existing is not None:
        return None

    started = utcnow() - timedelta(days=1)
    listing = Listing(
        title=DEMO_TITLE,
        description="Unlocked, 256GB, excellent condition. Auction only.",
        min_price=500.0,
        seller_info="Seller: live-demo",
        status=ListingStatus.active.value,
        starts_at=started,
        ends_at=started + timedelta(days=7),
    )
    session.add(listing)
    session.commit()
    session.refresh(listing)
    return listing
