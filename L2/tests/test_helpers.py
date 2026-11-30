from datetime import datetime
from unittest.mock import Mock
from types import SimpleNamespace
from zoneinfo import ZoneInfo
from django.contrib.auth.models import AnonymousUser
from django.test import SimpleTestCase
from service.views import (
    _can_change_order_status,
    _can_modify_order,
    _can_modify_review,
    _can_post_review,
    _fmt_dt_pair,
    _user_timezone,
)


class ViewHelperUnitTests(SimpleTestCase):
    def test_timezone_helper_uses_session_value(self):
        request = Mock(session={"tz": "Europe/Paris"}, GET={})
        self.assertEqual(str(_user_timezone(request)), "Europe/Paris")

    def test_timezone_helper_falls_back_for_invalid_zone(self):
        request = Mock(session={"tz": "Invalid/Zone"}, GET={})
        self.assertEqual(str(_user_timezone(request)), "UTC")

    def test_datetime_formatter_returns_empty_for_none(self):
        self.assertEqual(_fmt_dt_pair(None, ZoneInfo("UTC")), {"utc": "", "user": ""})

    def test_datetime_formatter_returns_both_timezones(self):
        dt = datetime(2026, 1, 1, 12, 0, tzinfo=ZoneInfo("UTC"))
        result = _fmt_dt_pair(dt, ZoneInfo("Europe/Paris"))
        self.assertEqual(result["utc"], "01/01/2026 12:00")
        self.assertEqual(result["user"], "01/01/2026 13:00")

    def test_anonymous_user_cannot_post_review(self):
        self.assertFalse(_can_post_review(AnonymousUser()))

    def test_special_no_user_account_cannot_post_review(self):
        user = Mock(is_authenticated=True, username=" NO USER ")
        self.assertFalse(_can_post_review(user))

    def test_regular_authenticated_user_can_post_review(self):
        user = Mock(is_authenticated=True, username="client")
        self.assertTrue(_can_post_review(user))

    def test_only_admin_or_master_can_change_order_status(self):
        ordinary = SimpleNamespace(is_superuser=False)
        self.assertFalse(_can_change_order_status(ordinary))
        master = SimpleNamespace(is_superuser=False, master_profile=object())
        self.assertTrue(_can_change_order_status(master))
        admin = SimpleNamespace(is_superuser=True)
        self.assertTrue(_can_change_order_status(admin))

    def test_order_modification_is_limited_to_owner_or_admin(self):
        order = SimpleNamespace(client_id=10)
        owner = SimpleNamespace(is_superuser=False, client_profile=SimpleNamespace(pk=10))
        self.assertTrue(_can_modify_order(owner, order))

        other = SimpleNamespace(is_superuser=False, client_profile=SimpleNamespace(pk=11))
        self.assertFalse(_can_modify_order(other, order))

        # A malformed/test profile without a primary key must be denied safely.
        malformed_profile = SimpleNamespace(is_superuser=False, client_profile=object())
        self.assertFalse(_can_modify_order(malformed_profile, order))

        admin = SimpleNamespace(is_superuser=True)
        self.assertTrue(_can_modify_order(admin, order))

    def test_review_modification_is_limited_to_author_or_admin(self):
        user = SimpleNamespace(is_superuser=False, id=7)
        review = SimpleNamespace(author_id=7)
        self.assertTrue(_can_modify_review(user, review))
        self.assertFalse(_can_modify_review(SimpleNamespace(is_superuser=False, id=8), review))
        self.assertTrue(_can_modify_review(SimpleNamespace(is_superuser=True, id=9), review))
