/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 00:06:39.135751
+ Revised: 	2026/12/28 05:36:11.796171
*/

//! The signed-in account, its profile and what premium adds to it.

use renar_model_api::{Palette, PasswordChange, PremiumStyle, ProfileUpdate, Token, User};
use reqwest::Method;

use crate::call::Bearer;
use crate::{Api, ApiError};

const VERIFICATION: &str = "/premium/verification-request";

impl Api {
    /// The signed-in reader.
    pub async fn me(&self) -> Result<User, ApiError> {
        self.get("/auth/me").answer().await
    }

    /// Changes the profile's fields that are set.
    pub async fn update_profile(&self, change: &ProfileUpdate) -> Result<User, ApiError> {
        let call = self.call(Method::PATCH, "/auth/profile");
        call.json(change).answer().await
    }

    /// Changes the password. Every other session of the account ends; this one goes on.
    pub async fn change_password(&self, change: &PasswordChange) -> Result<(), ApiError> {
        let _renewal = self.memory().renewal().await;
        let call = self.call(Method::POST, "/auth/change_password");
        let call = call.json(change).bearer(Bearer::Renewal);
        let token: Token = call.answer().await?;
        self.renew(token.access_token);
        Ok(())
    }

    /// Asks for the account to be deleted. It works until the server's wait is over; signing in again cancels it.
    pub async fn request_deletion(&self) -> Result<(), ApiError> {
        self.call(Method::DELETE, "/auth/me").done().await
    }

    /// Keeps the account after all.
    pub async fn cancel_deletion(&self) -> Result<User, ApiError> {
        let call = self.call(Method::POST, "/auth/me/cancel-deletion");
        call.answer().await
    }

    /// The colours premium offers.
    pub async fn premium_palette(&self) -> Result<Vec<String>, ApiError> {
        let palette: Palette = self.get("/premium/palette").answer().await?;
        Ok(palette.colors)
    }

    /// Changes the premium colours that are set; `Some(None)` clears one.
    pub async fn update_premium_style(&self, style: &PremiumStyle) -> Result<User, ApiError> {
        let call = self.call(Method::PATCH, "/premium/style");
        call.json(style).answer().await
    }

    /// Asks for the verified mark.
    pub async fn request_verification(&self) -> Result<User, ApiError> {
        self.call(Method::POST, VERIFICATION).answer().await
    }

    /// Takes the request for the verified mark back.
    pub async fn withdraw_verification(&self) -> Result<User, ApiError> {
        self.call(Method::DELETE, VERIFICATION).answer().await
    }
}
