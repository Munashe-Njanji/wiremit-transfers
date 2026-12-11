from app.domain.entities.recipient import Recipient
from app.infrastructure.persistence.models.recipient_model import RecipientModel


def to_domain(m: RecipientModel) -> Recipient:
    return Recipient(id=m.id, customer_id=m.customer_id, name=m.name, account_reference=m.account_reference)
