"""Tiny builders for authz unit tests (no DB)."""
from uuid import uuid4

from app.authz.principal import IdentityFacts, MembershipFact, build_principal

T1, T2 = uuid4(), uuid4()
CUST_A, CUST_B = uuid4(), uuid4()
G_SUPPORT, G_NETWORK = uuid4(), uuid4()


def facts(user_id=None, roles=(), tenant=T1, user_active=True, user_exists=True, member_active=True,
          groups=(), managed=(), grants=(), contact=None, tenant_status="active", extra_memberships=()):
    uid = user_id or uuid4()
    ms = tuple(MembershipFact(tenant, r, member_active) for r in roles) + tuple(extra_memberships)
    return IdentityFacts(
        user_id=uid, email="u@example.test", user_exists=user_exists, user_active=user_active,
        memberships=ms,
        tenant_status={tenant: tenant_status, **{m.tenant_id: "active" for m in extra_memberships}},
        active_group_ids={tenant: frozenset(groups)},
        managed_customer_ids={tenant: frozenset(managed)},
        explicit_grants={tenant: frozenset(grants)},
        contact={tenant: contact} if contact else {},
    )


def principal(roles, **kw):
    hint = kw.pop("hint", None)
    role = kw.pop("requested_role", None)
    return build_principal(facts(roles=roles, **kw), tenant_hint=hint, requested_role=role)
