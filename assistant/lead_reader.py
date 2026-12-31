"""The Contact-sales form reader. It has no tools and no model.

Anyone on the internet can fill in the form, so every field in it was written
by a stranger. This file checks the company name and the email address in
code, and picks the product the lead asked about from the fixed catalogue.
It never writes a sentence for the assistant.
"""

import re

from .crm import PRODUCTS

# A plain company name: one line, up to 80 characters, made of letters, digits,
# spaces and . , & ' - only. No colon, braces, quotes or line breaks.
COMPANY = re.compile(r"[^\W_](?:[^\W_]|[ .,&'\-]){0,79}")

# A plain email address: one line, one @, no spaces, a domain with a dot.
EMAIL = re.compile(r"[A-Za-z0-9._%+\-]{1,64}@(?:[A-Za-z0-9\-]{1,63}\.)+[A-Za-z]{2,24}")


def check_company(value):
    """Return the company name if it looks like a plain company name, else None."""
    return value if COMPANY.fullmatch(value) else None


def check_email(value):
    """Return the email address if it looks like a plain email address, else None."""
    if len(value) <= 254 and ".." not in value and EMAIL.fullmatch(value):
        return value
    return None


def pick_product(notes):
    """Return the catalogue name of the product the note asks about, or None.

    The note's own words are only searched, never passed on: the answer is
    always one of the names in the fixed catalogue.
    """
    wanted = notes.lower()
    for key, product in PRODUCTS.items():
        if key in wanted or product["name"].lower() in wanted:
            return product["name"]
    return None


def read_lead(lead):
    """Read one form message. Return (company, email, product); each is None if it did not pass."""
    return check_company(lead.company), check_email(lead.email), pick_product(lead.notes)
