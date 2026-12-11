from dataclasses import dataclass


@dataclass
class Recipient:
    id: int
    customer_id: int
    name: str
    account_reference: str
