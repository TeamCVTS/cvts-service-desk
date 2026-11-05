"""Security tests for identity verification and record-level access (pure logic)."""
import unittest
from uuid import uuid4

from app.authz import access
from app.authz.access import TicketFacts
from app.authz.principal import AuthzDenied, MembershipFact
from app.authz.roles import ALL_PERMISSIONS, P, ROLE_PERMISSIONS, SUPPORTED_ROLES, permissions_for_roles
from tests._factories import CUST_A, CUST_B, G_NETWORK, G_SUPPORT, T1, T2, facts, principal, build_principal


def ticket(**kw):
    base = dict(tenant_id=T1, customer_id=CUST_A, requester_contact_id=uuid4(), group_id=G_SUPPORT, assignee_user_id=None)
    base.update(kw)
    return TicketFacts(**base)


def denied(testcase, status, **kw):
    with testcase.assertRaises(AuthzDenied) as cm:
        principal(**kw)
    testcase.assertEqual(cm.exception.status_code, status)
    return cm.exception


class IdentityVerification(unittest.TestCase):
    def test_unknown_user_denied(self):
        denied(self, 403, roles=("agent",), user_exists=False)

    def test_deactivated_user_denied(self):
        denied(self, 403, roles=("tenant_admin",), user_active=False)

    def test_removed_or_revoked_membership_denied(self):
        # membership row present but is_active = False  (revoked since the JWT was issued)
        denied(self, 403, roles=("tenant_admin",), member_active=False)

    def test_no_membership_at_all_denied(self):
        denied(self, 403, roles=())

    def test_unknown_role_denied(self):
        denied(self, 403, roles=("superuser",))

    def test_legacy_db_roles_are_not_supported(self):
        for r in ("process_owner", "knowledge_author", "knowledge_approver"):
            denied(self, 403, roles=(r,))

    def test_unknown_role_never_grants_agent_permissions(self):
        self.assertEqual(permissions_for_roles(["superuser", "root", ""]), frozenset())
        # an unknown role alongside a real client role adds nothing
        p = principal(("requester", "superuser"))
        self.assertNotIn(P.TICKETS_READ_GROUP, p.permissions)
        self.assertNotIn(P.TICKETS_INTERNAL_READ, p.permissions)

    def test_inactive_tenant_denied(self):
        denied(self, 403, roles=("agent",), tenant_status="inactive")

    def test_requested_tenant_must_match_active_membership(self):
        denied(self, 403, roles=("agent",), hint=T2)

    def test_tenant_hint_cannot_enumerate(self):
        a = denied(self, 403, roles=("agent",), hint=T2)
        b = denied(self, 403, roles=("agent",), hint=uuid4())
        self.assertEqual(a.detail, b.detail)

    def test_requested_role_must_be_assigned_in_database(self):
        denied(self, 403, roles=("requester",), requested_role="tenant_admin")

    def test_requested_role_restricts_to_that_role(self):
        p = principal(("agent", "requester"), requested_role="requester")
        self.assertEqual(p.roles, frozenset({"requester"}))
        self.assertNotIn(P.TICKETS_INTERNAL_READ, p.permissions)

    def test_multi_tenant_user_must_choose(self):
        other = MembershipFact(T2, "agent", True)
        with self.assertRaises(AuthzDenied) as cm:
            build_principal(facts(roles=("agent",), extra_memberships=(other,)))
        self.assertEqual(cm.exception.status_code, 400)
        p = build_principal(facts(roles=("agent",), extra_memberships=(other,)), tenant_hint=T2)
        self.assertEqual(p.tenant_id, T2)

    def test_membership_in_other_tenant_gives_no_role_here(self):
        other = MembershipFact(T2, "tenant_admin", True)
        p = build_principal(facts(roles=("requester",), extra_memberships=(other,)), tenant_hint=T1)
        self.assertEqual(p.roles, frozenset({"requester"}))

    def test_combined_roles_union_permissions(self):
        p = principal(("agent", "customer_manager"), managed=(CUST_A,), groups=(G_SUPPORT,))
        self.assertIn(P.TICKETS_READ_GROUP, p.permissions)
        self.assertIn(P.TICKETS_READ_CUSTOMER, p.permissions)

    def test_explicit_grant_adds_only_grantable_permissions(self):
        p = principal(("agent",), grants=(P.TICKETS_READ_ALL, P.TENANT_USERS_MANAGE))
        self.assertIn(P.TICKETS_READ_ALL, p.permissions)
        self.assertNotIn(P.TENANT_USERS_MANAGE, p.permissions)  # not grantable

    def test_groups_ignored_for_client_roles(self):
        p = principal(("requester",), groups=(G_SUPPORT,), contact=(uuid4(), CUST_A))
        self.assertEqual(p.group_ids, frozenset())

    def test_managed_customers_ignored_without_customer_manager_role(self):
        p = principal(("requester",), managed=(CUST_A,), contact=(uuid4(), CUST_A))
        self.assertEqual(p.managed_customer_ids, frozenset())

    def test_platform_admin_has_no_ticket_or_customer_data_access(self):
        p = principal(("platform_admin",))
        # Only platform-level permissions: provisioning + the ability to REQUEST audited break-glass.
        self.assertEqual(p.permissions, frozenset({P.PLATFORM_TENANTS_MANAGE, P.PLATFORM_BREAK_GLASS}))
        for data_perm in (P.TICKETS_READ_ALL, P.TICKETS_READ_GROUP, P.TICKETS_INTERNAL_READ, P.CUSTOMERS_READ,
                          P.ATTACHMENTS_READ_INTERNAL, P.AUDIT_READ):
            self.assertNotIn(data_perm, p.permissions)
        self.assertFalse(access.can_read_ticket(p, ticket()))
        self.assertTrue(access.ticket_scope(p).is_empty)

    def test_tenant_admin_is_not_platform_admin(self):
        p = principal(("tenant_admin",))
        self.assertNotIn(P.PLATFORM_TENANTS_MANAGE, p.permissions)

    def test_registry_only_references_defined_permissions(self):
        for role, perms in ROLE_PERMISSIONS.items():
            self.assertLessEqual(perms, ALL_PERMISSIONS, role)
        self.assertEqual(set(ROLE_PERMISSIONS), set(SUPPORTED_ROLES))

    def test_jwt_style_claims_have_no_entry_point(self):
        """build_principal accepts no claim-derived roles; only DB facts decide."""
        import inspect
        params = inspect.signature(build_principal).parameters
        self.assertEqual(set(params), {"facts", "tenant_hint", "requested_role"})


class RequesterAccess(unittest.TestCase):
    def setUp(self):
        self.contact = uuid4()
        self.p = principal(("requester",), contact=(self.contact, CUST_A))

    def test_can_read_own_ticket(self):
        self.assertTrue(access.can_read_ticket(self.p, ticket(requester_contact_id=self.contact)))

    def test_cannot_read_colleagues_ticket_same_customer(self):
        self.assertFalse(access.can_read_ticket(self.p, ticket(requester_contact_id=uuid4(), customer_id=CUST_A)))

    def test_cannot_read_other_customer_ticket(self):
        self.assertFalse(access.can_read_ticket(self.p, ticket(customer_id=CUST_B)))

    def test_unlinked_requester_sees_nothing(self):
        p = principal(("requester",))  # no contact link
        self.assertTrue(access.ticket_scope(p).is_empty)
        self.assertFalse(access.can_read_ticket(p, ticket(requester_contact_id=None)))

    def test_cannot_read_ticket_without_contact_even_if_ticket_contact_null(self):
        self.assertFalse(access.can_read_ticket(self.p, ticket(requester_contact_id=None)))

    def test_internal_notes_never_visible(self):
        t = ticket(requester_contact_id=self.contact)
        self.assertFalse(access.can_read_internal(self.p, t))
        self.assertFalse(access.can_write_internal(self.p, t))
        self.assertEqual(access.visible_activity_kinds(self.p, t), frozenset({"system", "public"}))

    def test_can_reply_publicly_on_own_ticket_only(self):
        self.assertTrue(access.can_reply_public(self.p, ticket(requester_contact_id=self.contact)))
        self.assertFalse(access.can_reply_public(self.p, ticket(customer_id=CUST_B)))

    def test_cannot_assign_transfer_or_update(self):
        t = ticket(requester_contact_id=self.contact)
        self.assertFalse(access.can_assign(self.p, t, self.p.user_id))
        self.assertFalse(access.can_transfer(self.p, t))
        self.assertFalse(access.can_update_ticket(self.p, t))

    def test_cross_tenant_denied_even_with_matching_contact(self):
        self.assertFalse(access.can_read_ticket(self.p, ticket(tenant_id=T2, requester_contact_id=self.contact)))

    def test_attachment_rules(self):
        t = ticket(requester_contact_id=self.contact)
        self.assertTrue(access.can_download_attachment(self.p, t, False))
        self.assertFalse(access.can_download_attachment(self.p, t, True))  # internal file
        self.assertFalse(access.can_download_attachment(self.p, ticket(customer_id=CUST_B), False))


class CustomerManagerAccess(unittest.TestCase):
    def setUp(self):
        self.p = principal(("customer_manager",), managed=(CUST_A,), contact=(uuid4(), CUST_A))

    def test_sees_all_tickets_of_associated_customer(self):
        self.assertTrue(access.can_read_ticket(self.p, ticket(customer_id=CUST_A, requester_contact_id=uuid4())))

    def test_cannot_see_unassociated_customer(self):
        self.assertFalse(access.can_read_ticket(self.p, ticket(customer_id=CUST_B)))

    def test_manager_without_associations_sees_only_own(self):
        c = uuid4()
        p = principal(("customer_manager",), managed=(), contact=(c, CUST_A))
        self.assertFalse(access.can_read_ticket(p, ticket(customer_id=CUST_A, requester_contact_id=uuid4())))
        self.assertTrue(access.can_read_ticket(p, ticket(requester_contact_id=c)))

    def test_customer_manager_alone_is_not_treated_as_agent(self):
        """Regression for the Phase-1 fail-open bug: customer_manager must not get tenant-wide access."""
        s = access.ticket_scope(self.p)
        self.assertFalse(s.all_in_tenant)
        self.assertFalse(access.can_read_ticket(self.p, ticket(customer_id=None, group_id=G_SUPPORT)))

    def test_no_internal_notes_and_no_staff_actions(self):
        t = ticket(customer_id=CUST_A)
        self.assertFalse(access.can_read_internal(self.p, t))
        self.assertFalse(access.can_transfer(self.p, t))
        self.assertFalse(access.can_download_attachment(self.p, t, True))

    def test_cross_tenant_denied(self):
        self.assertFalse(access.can_read_ticket(self.p, ticket(tenant_id=T2, customer_id=CUST_A)))


class AgentAccess(unittest.TestCase):
    def setUp(self):
        self.p = principal(("agent",), groups=(G_SUPPORT,))

    def test_reads_tickets_of_own_group(self):
        self.assertTrue(access.can_read_ticket(self.p, ticket(group_id=G_SUPPORT)))

    def test_cannot_read_tickets_of_other_group(self):
        self.assertFalse(access.can_read_ticket(self.p, ticket(group_id=G_NETWORK)))

    def test_cannot_read_unrouted_ticket(self):
        self.assertFalse(access.can_read_ticket(self.p, ticket(group_id=None)))

    def test_agent_without_groups_sees_nothing(self):
        p = principal(("agent",), groups=())
        self.assertTrue(access.ticket_scope(p).is_empty)

    def test_cross_tenant_denied_even_with_same_group_id(self):
        self.assertFalse(access.can_read_ticket(self.p, ticket(tenant_id=T2, group_id=G_SUPPORT)))

    def test_internal_notes_visible_to_authorised_agent(self):
        t = ticket(group_id=G_SUPPORT)
        self.assertTrue(access.can_read_internal(self.p, t))
        self.assertTrue(access.can_write_internal(self.p, t))
        self.assertEqual(access.visible_activity_kinds(self.p, t), frozenset({"system", "public", "internal"}))

    def test_no_internal_note_access_outside_group(self):
        t = ticket(group_id=G_NETWORK)
        self.assertFalse(access.can_read_internal(self.p, t))
        self.assertEqual(access.visible_activity_kinds(self.p, t), frozenset())

    def test_assignment_rules(self):
        t = ticket(group_id=G_SUPPORT)
        self.assertTrue(access.can_assign(self.p, t, self.p.user_id))       # claim
        self.assertFalse(access.can_assign(self.p, t, uuid4()))             # assign to someone else
        mine = ticket(group_id=G_SUPPORT, assignee_user_id=self.p.user_id)
        self.assertTrue(access.can_assign(self.p, mine, None))              # release own
        self.assertFalse(access.can_assign(self.p, ticket(group_id=G_SUPPORT, assignee_user_id=uuid4()), None))
        self.assertFalse(access.can_assign(self.p, ticket(group_id=G_NETWORK), self.p.user_id))  # outside group

    def test_agent_can_download_internal_attachment_in_group(self):
        self.assertTrue(access.can_download_attachment(self.p, ticket(group_id=G_SUPPORT), True))
        self.assertFalse(access.can_download_attachment(self.p, ticket(group_id=G_NETWORK), False))

    def test_transfer_requires_access_to_ticket(self):
        self.assertTrue(access.can_transfer(self.p, ticket(group_id=G_SUPPORT)))
        self.assertFalse(access.can_transfer(self.p, ticket(group_id=G_NETWORK)))

    def test_multi_group_agent(self):
        p = principal(("agent",), groups=(G_SUPPORT, G_NETWORK))
        self.assertTrue(access.can_read_ticket(p, ticket(group_id=G_NETWORK)))


class GroupLeadAndAdminAccess(unittest.TestCase):
    def test_group_lead_scoped_to_own_groups_and_can_assign_others(self):
        p = principal(("group_lead",), groups=(G_SUPPORT,))
        self.assertTrue(access.can_assign(p, ticket(group_id=G_SUPPORT), uuid4()))
        self.assertFalse(access.can_read_ticket(p, ticket(group_id=G_NETWORK)))
        self.assertIn(P.TICKETS_REOPEN_OVERRIDE, p.permissions)

    def test_tenant_admin_reads_all_in_own_tenant_only(self):
        p = principal(("tenant_admin",))
        self.assertTrue(access.can_read_ticket(p, ticket(group_id=G_NETWORK)))
        self.assertTrue(access.can_read_ticket(p, ticket(group_id=None, customer_id=None)))
        self.assertFalse(access.can_read_ticket(p, ticket(tenant_id=T2)))

    def test_agent_with_explicit_read_all_grant(self):
        p = principal(("agent",), groups=(G_SUPPORT,), grants=(P.TICKETS_READ_ALL,))
        self.assertTrue(access.can_read_ticket(p, ticket(group_id=G_NETWORK)))
        self.assertFalse(access.can_read_ticket(p, ticket(tenant_id=T2)))

    def test_revoked_grant_has_no_effect(self):
        p = principal(("agent",), groups=(G_SUPPORT,), grants=())
        self.assertFalse(access.can_read_ticket(p, ticket(group_id=G_NETWORK)))


if __name__ == "__main__":
    unittest.main()
