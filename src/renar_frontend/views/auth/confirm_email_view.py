#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/20 13:20:00.000000
Revised: 2026/12/22 11:31:53.790725

Email confirmation code entry — reached from register_view (right after
account creation), from login_view (when /auth/login 403s with
"email_not_confirmed", the grace period having expired), and from a
still-logged-in but unconfirmed session (main.py's session-restore). The
first two are credential-based (username + password) against
routers/auth.py's /auth/confirm-email + /auth/resend-confirmation — see
their docstrings for why: an unconfirmed account past its grace period has
no way to obtain a token at all otherwise. The session-restore case already
holds a valid token, so it instead uses the bearer-token variants
/auth/confirm-email-session + /auth/resend-confirmation-session (see
use_session below).
"""
# File-size reason: over 500 lines until its split, planned in BACKLOG.md B39, lands.

import asyncio
import logging
import time

import flet as ft

from api_client import ApiClient, ApiError, LoginChallenge
from branding import animated_logo, drawing_logo, primary_button
from branding.text_colors import text_error
from branding.themes import accents, themed_view
from i18n import tr
from views.auth import login_challenge
from views.auth.auth_views import back_to_login, complete_login
from views.auth.authenticator_code import code_field, reveal_when_needed, typed_code
from views.auth.confirm_code import CodeTarget, forget_code, typed_address
from views.auth.current_account import correct_address
from views.ui import (
    api_error_message,
    close_dialog,
    handle_401,
    make_notifier,
    notice_card,
    notice_row,
    set_field_error,
)

_log = logging.getLogger(__name__)

# Mirrors users/email_confirmation.py's EMAIL_CONFIRMATION_GRACE_DAYS /
# CLEANUP_AFTER_DAYS / CODE_TTL_MINUTES on the backend. Not exposed via any
# API response, so kept in sync by hand — update both places together if
# either changes. _GRACE_DAYS specifically is only the "register"/
# "login_blocked" framing's fallback now — "login_reminder" uses the real
# per-account count from /auth/me's grace_days_remaining instead (see below).
_GRACE_DAYS = 7
_CLEANUP_DAYS = 14
_CODE_TTL_MINUTES = 15

# Client-side "Resend code" cooldown — not a substitute for the backend's own
# throttle (email_confirmation.py's RESEND_LIMIT/RESEND_WINDOW_MINUTES: 3
# per 5 minutes, which is what actually stops abuse), just UX so a repeated
# or double-tap doesn't sit there doing nothing until a 429 eventually comes
# back. Deliberately looser than the backend's window so a legitimate user
# waiting out this cooldown never trips the backend limit either.
_RESEND_COOLDOWN_SECONDS = 60

# Why the screen was opened without a session: see auth_views.py.
_CREDENTIAL_REASONS = ("register", "login_blocked")


# Size reason: over the limits until BACKLOG B39 splits it.
def confirm_email_view(page: ft.Page, api: ApiClient) -> ft.View:  # noqa: C901, PLR0914, PLR0915 until BACKLOG B39 splits it
    _ = tr(page)
    draft = getattr(page, "_auth_draft", {})
    username = (draft.get("username") or "").strip()
    password = draft.get("password") or ""
    # A still-logged-in user (restored session, or just logged in and still
    # inside the grace period) already proved identity via the token — no
    # need to ask for the password again. The credential-based paths
    # (register, login_blocked) never use a token, not even one that is
    # there: a saved one that couldn't be restored (server unreachable at
    # start) may belong to another account. See confirm_email_session's
    # docstring on the backend for why session mode doesn't apply once the
    # token/grace period is gone.
    confirm_reason = draft.get("confirm_reason")
    use_session = bool(api.token) and confirm_reason not in _CREDENTIAL_REASONS

    if not username and not use_session:
        # Lost state — e.g. the app was killed and relaunched mid-flow, or
        # this route was reached directly. Nothing to confirm with; send the
        # user back rather than build a form that can only ever 401.
        return themed_view(
            page,
            route="/confirm-email",
            controls=[
                ft.SafeArea(
                    ft.Container(
                        content=ft.Column(
                            [
                                ft.Text(_("Please log in again to continue."), size=16),
                                ft.TextButton(_("Back to login"), on_click=lambda e: page.navigate("/login")),
                            ],
                            alignment=ft.MainAxisAlignment.CENTER,
                            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                            spacing=16,
                        ),
                        expand=True,
                        alignment=ft.Alignment.CENTER,
                    ),
                    expand=True,
                ),
            ],
        )

    # Mutable, not a plain local: do_edit_email's closure needs to update it
    # after a successful edit, and _sent_to_controls' initial value below
    # needs to read it before that closure even exists.
    pending_email = draft.get("pending_email")
    target = CodeTarget(username, draft.get("email") or "", pending_email or "")
    _sent_at = target.take_up(page)

    def _sent_to_controls() -> list:
        """The address this code went to is the one fact on this screen
        worth a second look — a wrong one means the code goes nowhere the
        user can reach. Bolded inline (the translated template is split on
        its own {email} placeholder, not a hardcoded string split, so this
        stays correct for any locale) rather than left as a plain sentence,
        so it doesn't just blend into the surrounding whitespace."""
        address = target.address()
        if target.second_step and not address:
            return [ft.Text(_("Now check your new email address for another code."), size=13)]
        if not address:
            return [ft.Text(_("We sent a confirmation code to your email."), size=13)]
        prefix, _sep, suffix = _("We sent a code to {email}").partition("{email}")
        controls = [ft.Text(prefix, size=13)] if prefix else []
        controls.append(ft.Text(address, size=13, weight=ft.FontWeight.W_700, color=ft.Colors.ON_SURFACE))
        if suffix:
            controls.append(ft.Text(suffix, size=13))
        return controls

    # Shared look for both boxed notices below (see views.ui's notice_card,
    # also used for the persistent confirm-email nudge on the main tab
    # screens) — a small icon in its own tinted badge plus a left accent bar
    # instead of a full outline, reads as one deliberate component in two
    # colors, not two slightly-different boxes that happen to look similar.
    def _notice_card(icon: str, color: str, text: str) -> ft.Container:
        return notice_card(icon, color, text, width=340)

    # Wide letter-spacing + a monospace-leaning weight is the "one code, six
    # digits" look every OTP entry field uses; code_progress below (a thin
    # fill bar under the field) replaces Flet's default "0/6" counter with
    # something that reads at a glance instead of needing to be read at all.
    code = ft.TextField(
        label=_("6-digit code"),
        autofocus=True,
        width=320,
        max_length=6,
        keyboard_type=ft.KeyboardType.NUMBER,
        input_filter=ft.NumbersOnlyInputFilter(),
        text_align=ft.TextAlign.CENTER,
        text_style=ft.TextStyle(size=26, weight=ft.FontWeight.W_600, letter_spacing=10),
        counter="",
    )
    code_fill = ft.Container(
        width=0,
        height=3,
        bgcolor=ft.Colors.PRIMARY,
        border_radius=2,
        animate=ft.Animation(180, ft.AnimationCurve.EASE_OUT),
    )
    code_track = ft.Container(
        content=ft.Row([code_fill], alignment=ft.MainAxisAlignment.START),
        width=320,
        height=3,
        bgcolor=ft.Colors.with_opacity(0.12, ft.Colors.ON_SURFACE),
        border_radius=2,
    )

    def _on_code_change(e):
        error_text.visible = False
        code_fill.width = 320 * (len(code.value or "") / 6)
        page.update()

    code.on_change = _on_code_change

    # Pencil + visible label (not icon-only — that relies on a hover
    # tooltip a touch device never shows) right under the address it edits,
    # in email_line below, rather than a bare disconnected link elsewhere
    # on the screen.
    edit_email_button = ft.TextButton(
        content=ft.Text(_("Wrong email? Edit"), size=12),
        icon=ft.Icons.EDIT_OUTLINED,
        icon_color=ft.Colors.PRIMARY,
        style=ft.ButtonStyle(padding=ft.Padding(left=6, top=0, right=10, bottom=0)),
        on_click=lambda e: page.run_task(do_edit_email, e),
        # a change is edited or cancelled in Edit profile, and so is an address
        # that counts as confirmed: the server refuses both here
        visible=not pending_email and not target.second_step and confirm_reason != "voluntary",
    )
    # Its own line below the address, not squeezed onto the same one — a
    # realistic username@domain plus the edit label together overflow a
    # narrow phone width and clip the label off-screen if forced side by side.
    info_row = ft.Row(_sent_to_controls(), alignment=ft.MainAxisAlignment.CENTER, spacing=2, wrap=True)
    email_line = ft.Column([info_row, edit_email_button], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=0)
    error_text = ft.Text(color=text_error(), visible=False)

    stale_notice = _notice_card(ft.Icons.WARNING_AMBER_ROUNDED, accents(page)["yellow"], "")
    stale_notice.visible = False

    # Substrings of the backend's confirm-email detail strings that mean no
    # code will ever be accepted anymore (expired / burned by too many wrong
    # tries / never existed) — as opposed to "Incorrect code", which just
    # means try again. See routers/auth.py's _confirm_email_code.
    _SPENT_CODE_MARKERS = ("too many attempts", "no confirmation is pending")
    _STALE_CODE_MARKERS = ("expired", *_SPENT_CODE_MARKERS)

    def show_address() -> None:
        info_row.controls = _sent_to_controls()

    # Size reason: over the limits until BACKLOG B39 splits it.
    def set_stale(
        stale: bool,
        message: str | None = None,
        icon: str = ft.Icons.WARNING_AMBER_ROUNDED,
        color: str | None = None,
    ):
        color = color or accents(page)["yellow"]
        code.visible = not stale
        code_track.visible = not stale
        resend_link.visible = not stale
        error_text.visible = False
        stale_notice.visible = stale
        # The primary button always does whatever's actionable right now:
        # submit a code when one is live, or go fetch one when it isn't —
        # never a dead "Confirm" button sitting over a hidden input.
        confirm_button.icon = ft.Icons.OUTGOING_MAIL if stale else ft.Icons.CHECK_CIRCLE
        confirm_button.tooltip = _("Send code") if stale else _("Confirm")
        confirm_button.on_click = do_resend if stale else do_confirm
        if stale:
            stale_notice.content = notice_row(
                icon, color, message or _("This code is no longer valid. Send a new one below.")
            )
            stale_notice.bgcolor = ft.Colors.with_opacity(0.07, color)
            stale_notice.border = ft.Border(left=ft.BorderSide(3, color))
        else:
            code.value = ""
            code_fill.width = 0
            _refresh_buttons()  # the resend cooldown no longer applies to Confirm

    # A code that's just quietly expired without ever being submitted would
    # otherwise leave this screen showing "enter your code" forever — the
    # ApiError branch in do_confirm below only catches staleness reactively,
    # on submit. This mirrors the backend's TTL client-side so the screen
    # flips on its own once time's up. Re-armed (via a generation counter,
    # so a stale in-flight timer from a since-superseded code can't fire
    # late and undo things) every time a fresh code actually goes out:
    # initial mount, resend, edit-email, and the change_pending_new_email hop.
    #
    # `remaining_seconds=None` means "a code was just sent, start a full
    # window" — that also stamps it (see confirm_code.py), which is what lets
    # the mount-time check below resume an in-flight code instead of forcing
    # stale, when coming back to this screen and after an app restart alike.
    _expiry_watch = {"generation": 0}

    # The two resend affordances — resend_link (visible once a code is
    # active) and confirm_button itself once set_stale wires it to do_resend
    # — both need disabling together while the cooldown is live, so this is
    # one switch rather than two copies of the same disable/countdown logic.
    _resend_cooldown = {"generation": 0, "active": False}
    # A request in flight (busy) also disables both. Every writer sets its own flag
    # and calls _refresh_buttons, so the cooldown tick and a request can't re-enable
    # each other's button.
    busy_state = {"now": False}

    def _refresh_buttons() -> None:
        busy, cooling = busy_state["now"], _resend_cooldown["active"]
        resend_link.disabled = busy or cooling
        confirm_button.disabled = busy or (cooling and stale_notice.visible)

    def _set_resend_cooldown_ui(remaining: float) -> None:
        active = remaining > 0
        _resend_cooldown["active"] = active
        resend_link.content = (
            _("Resend code ({seconds}s)").format(seconds=int(remaining) + 1) if active else _("Resend code")
        )
        if stale_notice.visible:
            confirm_button.tooltip = (
                _("Wait {seconds}s to resend").format(seconds=int(remaining) + 1) if active else _("Send code")
            )
        _refresh_buttons()
        repaint()

    def repaint() -> None:
        """For the timers: they can outlive this screen's session."""
        try:
            page.update()
        except RuntimeError:
            _log.debug("confirm-email timer fired after the session closed", exc_info=True)

    def on_this_screen() -> bool:
        """The timers below belong to this screen: once the user has left it,
        they stop instead of updating controls nobody is looking at."""
        return page.route == "/confirm-email"

    def arm_resend_cooldown(sent_at: float | None) -> None:
        _resend_cooldown["generation"] += 1
        generation = _resend_cooldown["generation"]

        async def tick():
            while True:
                remaining = _RESEND_COOLDOWN_SECONDS - (time.time() - sent_at) if sent_at is not None else 0
                if _resend_cooldown["generation"] != generation or not on_this_screen():
                    return
                _set_resend_cooldown_ui(remaining)
                if remaining <= 0:
                    return
                await asyncio.sleep(1)

        page.run_task(tick)

    def arm_expiry_watch(remaining_seconds: float | None = None, sent_at: float | None = None):
        if remaining_seconds is None:
            sent_at = target.stamp(page)
            remaining_seconds = _CODE_TTL_MINUTES * 60
        _expiry_watch["generation"] += 1
        generation = _expiry_watch["generation"]

        async def watch():
            await asyncio.sleep(remaining_seconds)
            if _expiry_watch["generation"] != generation or stale_notice.visible or not on_this_screen():
                return
            set_stale(True)
            repaint()

        page.run_task(watch)
        # `sent_at` is always known here — freshly stamped just above for a
        # real send, or handed in by the mount-time resume branch below —
        # so the resend cooldown can be armed off the same instant the code
        # itself actually went out, not off "whenever this happens to run".
        arm_resend_cooldown(sent_at)

    account_state_text = None
    account_state_icon = ft.Icons.INFO_OUTLINE
    account_state_color = ft.Colors.PRIMARY
    if confirm_reason == "register":
        account_state_text = _(
            "Your account has been created and you can already log in — but you have {days} days to confirm "
            "your email. After that you won't be able to log in until you confirm, and an unconfirmed account "
            "is deleted after {cleanup_days} days."
        ).format(days=_GRACE_DAYS, cleanup_days=_CLEANUP_DAYS)
    elif confirm_reason == "login_reminder" and pending_email and draft.get("grace_days_remaining") is None:
        # a confirmed account changing its address: no deadline applies, unlike
        # to one that never confirmed any
        account_state_text = _(
            "Your email change to {email} isn't confirmed yet. Until then you keep using your current one."
        ).format(email=pending_email)
    elif confirm_reason == "login_reminder":
        # The real remaining count, from /auth/me's grace_days_remaining —
        # falls back to the full period only if an older cached session
        # somehow reached here without it (e.g. a draft built before this
        # field existed survived a hot-reload); every live call site sets it.
        days_left = draft.get("grace_days_remaining")
        if days_left is None:
            days_left = _GRACE_DAYS
        account_state_text = _(
            "You have {days} days left to confirm your email, or you won't be able to log in. Unconfirmed "
            "accounts are deleted after {cleanup_days} days."
        ).format(days=days_left, cleanup_days=_CLEANUP_DAYS)
    elif confirm_reason == "login_blocked":
        account_state_text = _(
            "Your account exists, but the {days}-day grace period to confirm your email has passed, so you "
            "can't log in until you confirm it. Unconfirmed accounts are deleted after {cleanup_days} days."
        ).format(days=_GRACE_DAYS, cleanup_days=_CLEANUP_DAYS)
        account_state_icon = ft.Icons.WARNING_AMBER_ROUNDED
        account_state_color = accents(page)["yellow"]
    elif confirm_reason == "voluntary":
        # Reached from profile_view's "Verify email" tile — only shown for an
        # email_confirmation_bypassed account (registered while confirmation
        # wasn't required, see models.py's User.email_confirmation_bypassed).
        # Nothing is gated on it, so this framing must read as an offer, not
        # the grace/cleanup warnings above.
        account_state_text = _(
            "Your email isn't required to be confirmed — you can verify it here anytime, but there's no obligation to."
        )
    account_state_control = _notice_card(account_state_icon, account_state_color, account_state_text or "")
    account_state_control.visible = account_state_text is not None

    # An account with an authenticator also needs its code to change the address
    # with the password (renar-backend's /auth/change-unconfirmed-email): known
    # from the first refusal on, so a later edit asks for it at once.
    needs_code = {"now": False}

    async def send_new_address(new_email: str, entered_code: str | None) -> dict:
        if use_session:  # the token proves who it is: no password, no code
            return await asyncio.to_thread(api.change_unconfirmed_email_session, new_email)
        return await asyncio.to_thread(
            api.change_unconfirmed_email, target.username, password, new_email, code=entered_code
        )

    # Size reason: over the limits until BACKLOG B39 splits it.
    async def do_edit_email(e):  # noqa: PLR0915 until BACKLOG B39 splits it
        email_field = ft.TextField(label=_("Email"), value=target.email, width=280, autofocus=True)
        code_tf = code_field(_("Authenticator code"), width=280, visible=needs_code["now"])
        dialog_error = ft.Text(color=text_error(), visible=False)
        saving = {"now": False}  # every save sends a code: a second tap must not

        async def save(ev):  # noqa: PLR0915 until BACKLOG B39 splits it
            new_email = typed_address(email_field.value or "")
            email_field.value = new_email
            entered_code = typed_code(code_tf) if code_tf.visible else None
            if saving["now"]:
                return
            if not new_email:
                set_field_error(page, dialog_error, _("Enter an email address"))
                return
            if code_tf.visible and not entered_code:
                set_field_error(page, dialog_error, _("Enter the code"))
                return
            saving["now"] = True
            try:
                result = await send_new_address(new_email, entered_code)
                target.corrected(result["email"])
                draft.update(username=target.username, email=target.email)
                show_address()
                if use_session:
                    correct_address(page, result["email"])
                set_stale(False)
                arm_expiry_watch()
                error_text.visible = False
                close_dialog(page, dialog)
                page.update()
                notify(_("A new code has been sent"))
            except ApiError as err:
                if session_ended(err):
                    close_dialog(page, dialog)
                elif reveal_when_needed(page, code_tf, dialog_error, err=err):
                    needs_code["now"] = True
                else:
                    set_field_error(page, dialog_error, api_error_message(err, _))
            except Exception as err:
                set_field_error(
                    page, dialog_error, api_error_message(err, _, _("Cannot reach server — is the backend running?"))
                )
            finally:
                saving["now"] = False

        dialog = ft.AlertDialog(
            title=ft.Text(_("Edit email address")),
            content=ft.Column([email_field, code_tf, dialog_error], tight=True, width=280),
            actions=[
                ft.TextButton(_("Cancel"), on_click=lambda e: close_dialog(page, dialog)),
                ft.TextButton(_("Save"), on_click=lambda e: page.run_task(save, e)),
            ],
        )
        page.show_dialog(dialog)

    confirm_button = primary_button(ft.Icons.CHECK_CIRCLE, _("Confirm"), on_click=None)
    loading_ring = animated_logo(24, page=page)
    loading_overlay = ft.Container(loading_ring, alignment=ft.Alignment.CENTER, width=320, height=48, visible=False)
    notify = make_notifier(page)

    def set_busy(busy: bool):
        busy_state["now"] = busy
        code.disabled = busy
        edit_email_button.disabled = busy
        _refresh_buttons()
        confirm_button.icon_color = ft.Colors.TRANSPARENT if busy else None
        confirm_button.opacity = 0.5 if busy else 1
        loading_overlay.visible = busy
        page.update()

    def session_ended(err: ApiError) -> bool:
        """Signed out because the session expired; without one, a 401 is a
        wrong password, to be shown."""
        return use_session and handle_401(page, api, err)

    def show_refusal(err: ApiError) -> None:
        if session_ended(err):
            return
        detail = err.detail.lower()
        if err.status_code == 409 or any(marker in detail for marker in _SPENT_CODE_MARKERS):
            # no code is left: the next one goes to the current address again
            forget_code(page)
            target.second_step = False
            show_address()
        if any(marker in detail for marker in _STALE_CODE_MARKERS):
            set_stale(True)
            page.update()
        else:
            set_field_error(page, error_text, api_error_message(err, _))

    confirmed = {"now": False}  # the last code was accepted: what is left is to log in

    async def accepts(entered: str) -> bool:
        """Whether it was the last code; else the second step has begun."""
        if use_session:
            result = await asyncio.to_thread(api.confirm_email_session, entered)
        else:
            result = await asyncio.to_thread(api.confirm_email, target.username, password, entered)
        if result.get("status") != "change_pending_new_email":
            forget_code(page)
            return True
        # the OLD address just authorized the change — not done yet: a fresh
        # code was sent to the NEW address, still on this screen
        code.value = ""
        code_fill.width = 0
        target.second_step = True
        edit_email_button.visible = False
        show_address()
        arm_expiry_watch()
        page.update()
        notify(_("A new code was sent to your new email address"))
        return False

    async def log_in() -> None:
        if not use_session:  # else the valid token just resumes
            try:
                await asyncio.to_thread(api.login, target.username, password)
            except LoginChallenge as challenge:  # the account's authenticator comes next
                page.navigate(login_challenge.remember(page, challenge))
                return
            except ApiError as err:
                if err.status_code != 401 or "@" not in target.username:
                    raise
                # the address that let the code in is no longer the account's
                page._auth_draft = {"username": ""}  # the password is not kept for the next visit
                notify(_("Your email is changed. Log in with the new one."))
                page.navigate("/login")
                return
        await complete_login(page, api)

    async def do_confirm(e):
        if busy_state["now"]:
            return  # Enter and a tap together: one code goes out
        error_text.visible = False
        entered = (code.value or "").strip()
        if len(entered) != 6:
            set_field_error(page, error_text, _("Enter the 6-digit code"))
            return
        set_busy(True)
        try:
            confirmed["now"] = confirmed["now"] or await accepts(entered)
            if confirmed["now"]:
                await log_in()
        except ApiError as err:
            show_refusal(err)
        except Exception as err:
            set_field_error(
                page, error_text, api_error_message(err, _, _("Cannot reach server — is the backend running?"))
            )
        finally:
            set_busy(False)

    async def do_resend(e):
        if busy_state["now"]:
            return  # a second tap would send a second code
        set_busy(True)
        try:
            if use_session:
                await asyncio.to_thread(api.resend_confirmation_session)
            else:
                await asyncio.to_thread(api.resend_confirmation, target.username, password)
            set_stale(False)
            arm_expiry_watch()
            page.update()
            notify(_("A new code has been sent"))
        except ApiError as err:
            if not session_ended(err):
                notify(api_error_message(err, _), error=True)
        except Exception as err:
            notify(api_error_message(err, _, _("Cannot reach server — is the backend running?")), error=True)
        finally:
            set_busy(False)

    code.on_submit = do_confirm

    # Secondary path for "the code's still valid but never arrived" — the
    # primary button already IS the resend action once a code goes stale
    # (see set_stale), so this stays hidden then to avoid offering the same
    # action twice.
    resend_link = ft.TextButton(_("Resend code"), on_click=lambda e: page.run_task(do_resend, e))

    async def resume_session():
        if back_button.disabled:
            return  # already on its way
        back_button.disabled = True
        set_busy(True)
        try:
            await complete_login(page, api)
        except ApiError as err:
            if not session_ended(err):
                set_field_error(page, error_text, api_error_message(err, _))
        except Exception as err:
            set_field_error(
                page, error_text, api_error_message(err, _, _("Cannot reach server — is the backend running?"))
            )
        finally:
            back_button.disabled = False
            set_busy(False)

    back_button = ft.IconButton(
        ft.Icons.ARROW_BACK,
        tooltip=_("Back") if use_session else _("Back to login"),
        # session mode: still logged in, so "back" means dismiss the
        # reminder and resume, not log out
        on_click=(lambda e: page.run_task(resume_session)) if use_session else (lambda e: back_to_login(page)),
    )

    # Only meaningful in session mode: the credential-based paths (register,
    # login_blocked) never held a token to begin with, so back_button already
    # lands on /login with nothing to sign out of. A still-logged-in user
    # stuck on this reminder otherwise has no way off it except confirming
    # or waiting out the grace period — this gives them an explicit exit.
    # The common "Not you? Sign out" idiom (Google et al.) instead of a
    # passive "Signed in as X" statement with a separate action tacked on:
    # the identity fact and the escape hatch are the same sentence, since
    # the only reason to know who's signed in here is to decide whether to
    # sign out of them.
    identity_row = ft.TextButton(
        content=ft.Text(_("Not {username}? Sign out").format(username=username), size=12),
        on_click=lambda e: (api.logout(), page.navigate("/login")),
        # only show when we actually know who's signed in — an empty username
        # would produce "Not ? Sign out", which is confusing
        visible=use_session and bool(username),
    )

    # Soft ambient glow under the CTA — same blurred-shadow-not-hard-stroke
    # idea as branding.py's username halo, tinted with the theme's warning
    # accent (the yellow role) rather than a generic drop shadow.
    confirm_row = ft.Container(
        content=ft.Stack([confirm_button, loading_overlay]),
        shadow=ft.BoxShadow(
            blur_radius=20, color=ft.Colors.with_opacity(0.35, accents(page)["yellow"]), offset=ft.Offset(0, 6)
        ),
    )
    # A code sent by another screen (creating the account, saving a new address
    # in Edit profile), by an earlier visit to this one or by an earlier run
    # resumes its remaining window: see confirm_code.py. With no stamp for this
    # account nothing tells when its last code went out, and assuming it fresh
    # would show an input that can only ever reject, so only Send code is
    # offered.
    set_stale(False)  # baseline: also wires confirm_button to do_confirm before any branch below
    _elapsed = time.time() - _sent_at if _sent_at is not None else None
    if _elapsed is not None and _elapsed < _CODE_TTL_MINUTES * 60:
        arm_expiry_watch(remaining_seconds=_CODE_TTL_MINUTES * 60 - _elapsed, sent_at=_sent_at)
    else:
        set_stale(
            True,
            message=_("Request a new code below to confirm your email."),
            icon=ft.Icons.MARK_EMAIL_UNREAD_OUTLINED,
            color=ft.Colors.PRIMARY,
        )

    # Five groups — why → who → which email → act → leave — on a three-tier
    # gap scale instead of ad hoc spacer heights: TIGHT within a group (facts
    # that belong on the same visual line of thought), RELATED between
    # adjacent groups that are still both "context", GROUP at the two real
    # breaks (context → action, action → leave). Kept deliberately snug —
    # this screen has few, short elements, so generous spacing reads as
    # empty rather than airy and buries which line actually matters (the
    # target email, see _sent_to_controls) under a sea of identical gaps.
    _GAP_TIGHT, _GAP_RELATED, _GAP_GROUP = 4, 8, 16

    form = ft.Column(
        [
            drawing_logo(96, page=page),
            ft.Text(_("Confirm your email"), size=28, weight=ft.FontWeight.BOLD),
            ft.Container(height=_GAP_RELATED),
            account_state_control,
            ft.Container(height=_GAP_TIGHT),
            identity_row,
            ft.Container(height=_GAP_TIGHT),
            email_line,
            ft.Container(height=_GAP_GROUP),
            code,
            code_track,
            error_text,
            stale_notice,
            ft.Container(height=_GAP_RELATED),
            confirm_row,
            resend_link,
            ft.Container(height=_GAP_GROUP),
            back_button,
        ],
        alignment=ft.MainAxisAlignment.CENTER,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    )

    return themed_view(
        page,
        route="/confirm-email",
        controls=[ft.SafeArea(ft.Container(content=form, expand=True, alignment=ft.Alignment.CENTER), expand=True)],
    )
