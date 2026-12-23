#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 02:34:22.978927
Revised: 2026/12/23 12:38:54.396493

The authenticator calls of ApiClient: a right password that needs the code next
raises LoginChallenge (401 code_required, 403 authenticator_required) and gives no
token; any other 401/403 stays a plain ApiError; the code step and the set-up send
the challenge in place of the session token and take the token they answer with;
the signed-in calls (status, new codes, turn off) use the session.
"""

from unittest.mock import MagicMock

import pytest

from api_client import AUTHENTICATOR_REQUIRED, CODE_REQUIRED, ApiClient, ApiError, LoginChallenge

pytestmark = pytest.mark.regression


def _client(token=None):
    api = ApiClient(base_url="http://test.invalid")
    api.token = token
    return api


def _stub(api, status_code=200, body=None):
    resp = MagicMock(status_code=status_code, text="err")
    if body is None:
        resp.json.side_effect = ValueError("no body")
    else:
        resp.json.return_value = body
    request = MagicMock(return_value=resp)
    api._client.request = request
    return request


def _auth_header(request):
    return request.call_args.kwargs["headers"].get("Authorization")


@pytest.mark.parametrize(("status", "detail"), [(401, CODE_REQUIRED), (403, AUTHENTICATOR_REQUIRED)])
def test_login_raises_the_challenge_and_takes_no_token(status, detail):
    api = _client()
    _stub(api, status, {"detail": detail, "challenge": "ch-1"})
    with pytest.raises(LoginChallenge) as caught:
        api.login("alice", "pw")
    assert (caught.value.status_code, caught.value.detail, caught.value.challenge) == (status, detail, "ch-1")
    assert api.token is None


def test_a_challenge_is_still_an_api_error():
    """Callers that only know ApiError (older screens) still see a refusal."""
    assert issubclass(LoginChallenge, ApiError)


@pytest.mark.parametrize(
    "body",
    [
        {"detail": "Incorrect username or password"},
        {"detail": CODE_REQUIRED},
        {"detail": CODE_REQUIRED, "challenge": 7},
        ["not", "a", "dict"],
        None,
    ],
)
def test_other_refusals_stay_plain_api_errors(body):
    api = _client()
    _stub(api, 401, body)
    with pytest.raises(ApiError) as caught:
        api.login("alice", "pw")
    assert not isinstance(caught.value, LoginChallenge)


def test_a_challenge_detail_on_another_status_is_not_a_challenge():
    api = _client()
    _stub(api, 400, {"detail": CODE_REQUIRED, "challenge": "ch-1"})
    with pytest.raises(ApiError) as caught:
        api.login("alice", "pw")
    assert not isinstance(caught.value, LoginChallenge)


def test_login_with_code_posts_challenge_and_code_then_takes_the_token():
    api = _client()
    request = _stub(api, 200, {"access_token": "tok-1", "token_type": "bearer"})
    api.login_with_code("ch-1", "123456")
    args, kwargs = request.call_args
    assert args[:2] == ("POST", "/auth/login/code")
    assert kwargs["json"] == {"challenge": "ch-1", "code": "123456"}
    assert api.token == "tok-1"


def test_wrong_code_takes_no_token():
    api = _client()
    _stub(api, 401, {"detail": "Wrong authenticator code"})
    with pytest.raises(ApiError):
        api.login_with_code("ch-1", "000000")
    assert api.token is None


def test_begin_during_sign_in_sends_the_challenge():
    api = _client()
    request = _stub(api, 200, {"secret": "ABCD", "otpauth_uri": "otpauth://totp/x"})
    assert api.authenticator_begin("ch-1")["secret"] == "ABCD"
    assert request.call_args.args[:2] == ("POST", "/auth/authenticator/begin")
    assert _auth_header(request) == "Bearer ch-1"
    assert "json" not in request.call_args.kwargs  # the challenge already proved the password


def test_begin_when_signed_in_sends_the_session_token_and_the_password():
    api = _client("tok-0")
    request = _stub(api, 200, {"secret": "ABCD", "otpauth_uri": "otpauth://totp/x"})
    api.authenticator_begin(password="pw-1")
    assert request.call_args.kwargs["json"] == {"current_password": "pw-1"}
    assert _auth_header(request) == "Bearer tok-0"


def test_confirm_during_sign_in_takes_the_token_and_returns_the_codes():
    api = _client()
    request = _stub(api, 200, {"recovery_codes": ["a", "b"], "access_token": "tok-2"})
    assert api.authenticator_confirm("123456", "ch-1") == ["a", "b"]
    assert request.call_args.kwargs["json"] == {"code": "123456"}
    assert _auth_header(request) == "Bearer ch-1"
    assert api.token == "tok-2"


def test_confirm_when_signed_in_keeps_the_session():
    api = _client("tok-0")
    _stub(api, 200, {"recovery_codes": ["a"]})
    assert api.authenticator_confirm("123456") == ["a"]
    assert api.token == "tok-0"


def test_status_new_codes_and_disable_use_the_session():
    api = _client("tok-0")
    request = _stub(api, 200, {"enabled": True, "required": False, "recovery_codes_left": 9})
    assert api.authenticator_status()["recovery_codes_left"] == 9
    assert request.call_args.args[:2] == ("GET", "/auth/authenticator")
    request = _stub(api, 200, {"recovery_codes": ["x"]})
    assert api.authenticator_new_codes("111111") == ["x"]
    assert request.call_args.args[:2] == ("POST", "/auth/authenticator/recovery-codes")
    assert request.call_args.kwargs["json"] == {"code": "111111"}
    request = _stub(api, 204)
    api.authenticator_disable("222222")
    assert request.call_args.args[:2] == ("POST", "/auth/authenticator/disable")
    assert request.call_args.kwargs["json"] == {"code": "222222"}
    assert _auth_header(request) == "Bearer tok-0"


def test_change_password_sends_the_code_only_when_given():
    api = _client("tok-0")
    request = _stub(api, 200, {"access_token": "tok-3"})
    api.change_password("old", "new-password", code="123456")
    assert request.call_args.kwargs["json"] == {
        "current_password": "old",
        "new_password": "new-password",
        "code": "123456",
    }
    assert api.token == "tok-3"
