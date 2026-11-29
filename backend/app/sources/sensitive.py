"""Sensitive columns: which column names suggest personal data or secrets.

Why: the rule works on any database, from the name alone. Flagged columns are never
shown, never sampled for the model and never put in the value dictionary.
"""
import re

# a word containing one of these is enough ("EmailAddress", "passwordhash", "dateofbirth")
CONTAINED = ("email", "phone", "address", "street", "postal", "postcode", "zipcode", "birth",
             "passw", "creditcard", "cardnumber", "ipaddr")
# these only count as a whole word ("mobile" is, "automobile" is not)
WHOLE = {"mail", "mobile", "fax", "zip", "dob", "hash", "ssn", "cpf", "cardno"}
# two words that only mean something together ("e_mail", "credit_card", "card number")
PAIRS = {("e", "mail"), ("credit", "card"), ("card", "number"), ("card", "no"), ("ip", "address")}


def words_of(name):
    """'BillingPostalCode' and 'billing_postal_code' -> ['billing', 'postal', 'code']."""
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", name)
    spaced = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", spaced)  # "IPAddress"
    return re.findall(r"[a-z]+", spaced.lower())


def is_sensitive(name):
    words = words_of(name)
    if any(word in WHOLE or any(part in word for part in CONTAINED) for word in words):
        return True
    return any(pair in PAIRS for pair in zip(words, words[1:]))
