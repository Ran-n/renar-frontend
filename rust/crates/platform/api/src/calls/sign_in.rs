/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 00:06:39.855539
+ Revised: 	2026/12/29 09:25:36.326242
*/

//! Signing up, signing in, and the authenticator.

use renar_model_api::{
    AuthenticatorCode, AuthenticatorConfirmed, AuthenticatorSecret, AuthenticatorStatus,
    ChangeUnconfirmedEmailResult, ConfirmEmailResult, LoginCodeRequest, RecoveryCodes,
    Registration, RegistrationStatus, SetUpBegin, Token, User, UsernameAvailability,
};
use reqwest::Method;
use serde_json::json;

use crate::call::Bearer;
use crate::{Api, ApiError, Challenge};

/// A username and its password.
#[derive(Clone, Copy)]
pub struct Credentials<'a> {
    /// The username, or the account's email.
    pub username: &'a str,
    /// The password.
    pub password: &'a str,
}

/// What proves, with the session, that whoever changes the account's address owns it.
#[derive(Clone, Copy)]
pub struct Owner<'a> {
    /// The account's password.
    pub password: &'a str,
    /// Its authenticator's code, when it has one.
    pub code: Option<&'a str>,
}

/// What proves that whoever sets up an authenticator owns the account.
#[derive(Clone, Copy)]
pub enum Proof<'a> {
    /// The sign-in that asks for it.
    SigningIn(&'a Challenge),
    /// The signed-in account's password.
    Password(&'a str),
}

impl Api {
    /// Signs in and saves the session. An account with an authenticator answers [`ApiError::Challenged`] first.
    pub async fn sign_in(&self, who: Credentials<'_>) -> Result<(), ApiError> {
        let form = [("username", who.username), ("password", who.password)];
        let call = self.call(Method::POST, "/auth/login").form(&form);
        let token: Token = call.bearer(Bearer::Nobody).answer().await?;
        self.enter(token.access_token);
        Ok(())
    }

    /// The second step of signing in: the authenticator's code, or a recovery code.
    pub async fn sign_in_with_code(
        &self,
        challenge: &Challenge,
        code: &str,
    ) -> Result<(), ApiError> {
        let body = LoginCodeRequest {
            challenge: challenge.proof.clone(),
            code: code.to_owned(),
        };
        let call = self.call(Method::POST, "/auth/login/code").json(&body);
        let token: Token = call.bearer(Bearer::Nobody).answer().await?;
        self.enter(token.access_token);
        Ok(())
    }

    /// Whether anyone can sign up, or only with an invitation.
    pub async fn registration_status(&self) -> Result<RegistrationStatus, ApiError> {
        self.get("/auth/registration-status").answer().await
    }

    /// Whether signing up as `name` would work now.
    pub async fn username_available(&self, name: &str) -> Result<UsernameAvailability, ApiError> {
        let call = self.get("/auth/username-available").with("username", name);
        call.answer().await
    }

    /// Signs up. It doesn't sign in.
    pub async fn register(&self, form: &Registration) -> Result<User, ApiError> {
        let call = self.call(Method::POST, "/auth/register").json(form);
        call.bearer(Bearer::Nobody).answer().await
    }

    /// Confirms the email address with the code sent to it. `who` is for an account that can't sign in until it did;
    /// without it, the signed-in one.
    pub async fn confirm_email(
        &self,
        who: Option<Credentials<'_>>,
        code: &str,
    ) -> Result<ConfirmEmailResult, ApiError> {
        let (path, body) = match who {
            None => ("/auth/confirm-email-session", json!({ "code": code })),
            Some(Credentials { username, password }) => (
                "/auth/confirm-email",
                json!({ "username": username, "password": password, "code": code }),
            ),
        };
        self.call(Method::POST, path).json(&body).answer().await
    }

    /// Sends the code again; `who` as in [`Api::confirm_email`].
    pub async fn resend_confirmation(&self, who: Option<Credentials<'_>>) -> Result<(), ApiError> {
        let Some(Credentials { username, password }) = who else {
            let path = "/auth/resend-confirmation-session";
            return self.call(Method::POST, path).done().await;
        };
        let body = json!({ "username": username, "password": password });
        let call = self.call(Method::POST, "/auth/resend-confirmation");
        call.json(&body).done().await
    }

    /// Corrects an address that was never confirmed, for the signed-in account.
    pub async fn correct_email(
        &self,
        email: &str,
        owner: Owner<'_>,
    ) -> Result<ChangeUnconfirmedEmailResult, ApiError> {
        let mut body = json!({ "email": email, "current_password": owner.password });
        if let Some(code) = owner.code {
            body["code"] = code.into();
        }
        let call = self.call(Method::POST, "/auth/change-unconfirmed-email-session");
        call.json(&body).answer().await
    }

    /// Corrects an address that was never confirmed, for an account that can't sign in until it is. `code` is its
    /// authenticator's, when it has one.
    pub async fn correct_email_of(
        &self,
        who: Credentials<'_>,
        email: &str,
        code: Option<&str>,
    ) -> Result<ChangeUnconfirmedEmailResult, ApiError> {
        let mut body =
            json!({ "username": who.username, "password": who.password, "email": email });
        if let Some(code) = code {
            body["code"] = code.into();
        }
        let call = self.call(Method::POST, "/auth/change-unconfirmed-email");
        call.json(&body).answer().await
    }

    /// Whether the signed-in account has an authenticator.
    pub async fn authenticator(&self) -> Result<AuthenticatorStatus, ApiError> {
        self.get("/auth/authenticator").answer().await
    }

    /// The secret of a new authenticator, which isn't on until [`Api::confirm_authenticator`].
    pub async fn begin_authenticator(
        &self,
        proof: Proof<'_>,
    ) -> Result<AuthenticatorSecret, ApiError> {
        let call = self.call(Method::POST, "/auth/authenticator/begin");
        let call = match proof {
            Proof::SigningIn(challenge) => call.bearer(Bearer::Proof(&challenge.proof)),
            Proof::Password(password) => call.json(&SetUpBegin {
                current_password: Some(password.to_owned()),
            }),
        };
        call.answer().await
    }

    /// Turns the new authenticator on with its first code; answers the recovery codes, which are shown once. During a
    /// sign-in (`challenge`) it also signs in.
    pub async fn confirm_authenticator(
        &self,
        challenge: Option<&Challenge>,
        code: &str,
    ) -> Result<Vec<String>, ApiError> {
        let call = self.with_code("/auth/authenticator/confirm", code);
        let call = match challenge {
            Some(challenge) => call.bearer(Bearer::Proof(&challenge.proof)),
            None => call,
        };
        let done: AuthenticatorConfirmed = call.answer().await?;
        if let Some(token) = done.access_token {
            self.enter(token);
        }
        Ok(done.recovery_codes)
    }

    /// New recovery codes in place of the old ones.
    pub async fn new_recovery_codes(&self, code: &str) -> Result<Vec<String>, ApiError> {
        let call = self.with_code("/auth/authenticator/recovery-codes", code);
        let codes: RecoveryCodes = call.answer().await?;
        Ok(codes.recovery_codes)
    }

    /// Turns the authenticator off.
    pub async fn disable_authenticator(&self, code: &str) -> Result<(), ApiError> {
        let call = self.with_code("/auth/authenticator/disable", code);
        call.done().await
    }

    fn with_code(&self, path: &str, code: &str) -> crate::call::Call<'_> {
        self.call(Method::POST, path).json(&AuthenticatorCode {
            code: code.to_owned(),
        })
    }
}
