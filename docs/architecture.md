# Architecture

A modular monolith in four layers. Dependencies point inwards: `api/web -> application -> domain <- infrastructure`.

```mermaid
%%{init: {'theme': 'base', 'themeVariables': { 'fontSize': '13px', 'fontFamily': 'Segoe UI, Inter, sans-serif', 'lineColor': '#475569'}}}%%
flowchart TB
  subgraph DELIVERY ["1. Delivery"]
    direction LR
    API["<b>REST API</b> (app/api)"]
    WEB["<b>Jinja Web</b> (app/web)"]
  end

  subgraph APP ["2. Application"]
    direction LR
    SVC["<b>TransferService</b>"] --> UC["<b>Use Cases</b><br/>create · get · cancel · list"] --> UOWI[("<b>UnitOfWork</b><br/>(Interface)")]
  end

  subgraph DOMAIN ["3. Domain"]
    DOM["<b>Entities & Value Objects</b> · Transfer · Money · FeePolicy"]
  end

  subgraph INFRA ["4. Infrastructure"]
    direction LR
    UOW["<b>SqlAlchemyUoW</b>"] --> REPO["<b>Repos & Mappers</b>"] --> ORM["<b>ORM</b>"] --> PG[("<b>PostgreSQL</b>")]
  end

  API --> SVC
  WEB --> SVC
  UC --> DOM
  UOWI -. "implements" .-> UOW

  %% Crisp white cards with subtle color borders
  style DELIVERY fill:#f8fafc,stroke:#0284c7,stroke-width:1.5px,color:#0f172a
  style APP fill:#f8fafc,stroke:#7c3aed,stroke-width:1.5px,color:#0f172a
  style DOMAIN fill:#f0fdf4,stroke:#16a34a,stroke-width:1.5px,color:#0f172a
  style INFRA fill:#f8fafc,stroke:#ea580c,stroke-width:1.5px,color:#0f172a

  style API fill:#ffffff,stroke:#0284c7,color:#0f172a
  style WEB fill:#ffffff,stroke:#0284c7,color:#0f172a
  style SVC fill:#ffffff,stroke:#7c3aed,color:#0f172a
  style UC fill:#ffffff,stroke:#7c3aed,color:#0f172a
  style UOWI fill:#ffffff,stroke:#7c3aed,color:#0f172a
  style DOM fill:#ffffff,stroke:#16a34a,color:#0f172a
  style UOW fill:#ffffff,stroke:#ea580c,color:#0f172a
  style REPO fill:#ffffff,stroke:#ea580c,color:#0f172a
  style ORM fill:#ffffff,stroke:#ea580c,color:#0f172a
  style PG fill:#ffffff,stroke:#ea580c,color:#0f172a
```

## Layers
| Layer | Path | Responsibility |
|---|---|---|
| Domain | `app/domain` | `Money` (Decimal, ROUND_HALF_UP), `FeePolicy`, `Transfer` lifecycle, repository **interfaces**. No SQLAlchemy/FastAPI imports. |
| Application | `app/application` | Use cases + `TransferService`. Talks only to the `UnitOfWork` interface, never to SQLAlchemy. |
| Infrastructure | `app/infrastructure/persistence` | ORM models, mappers (ORM row <-> domain entity), concrete repositories, `SqlAlchemyUnitOfWork`. |
| Delivery | `app/api`, `app/web` | HTTP only: validate, call the service, translate errors. The REST API and the Jinja pages call the **same** `TransferService`. |

## Key decisions
- **Domain entities are not ORM rows.** `Transfer` has behaviour (`create`, `cancel`, `mark_paid`, `mark_failed`); status and timestamps change together or not at all. Mappers copy state in/out.
- **Repository pattern.** Interfaces live in `domain/repositories`; SQLAlchemy implementations in infrastructure. Repositories never commit.
- **Unit of Work** owns the transaction. `with uow:` opens a session; leaving without `commit()` rolls back, so a failure can never leave a partial write. Tests swap in `tests/fakes.py`, so application logic is tested without a database.
- **Authoritative fee.** Computed in the domain at creation. The `/fee-preview` endpoint and the JS preview only *display* it.
- **Concurrency.** Cancel takes a row lock (`SELECT ... FOR UPDATE`); idempotency is decided by a unique constraint `(customer_id, idempotency_key)` and a lost race is replayed (tested with threads on PostgreSQL).
- **Schema is owned by SQL.** `database/schema.sql` creates tables; the ORM never calls `create_all`. A test asserts ORM columns equal the real database columns.
- **Sidebar omitted.** The brief's tree lists `sidebar.html`; with a handful of pages a top nav is enough, so no empty component was created.
