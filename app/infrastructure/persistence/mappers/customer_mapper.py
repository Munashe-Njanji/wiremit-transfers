from app.domain.entities.customer import Customer
from app.infrastructure.persistence.models.customer_model import CustomerModel


def to_domain(m: CustomerModel) -> Customer:
    return Customer(id=m.id, name=m.name, email=m.email, created_at=m.created_at)
