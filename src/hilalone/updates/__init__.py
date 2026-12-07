"""Paket manajemen pembaruan aplikasi desktop HILALONE melalui GitHub Releases.

Menggunakan lazy import (PEP 562) agar startup tidak memuat ``urllib``, ``http.client``,
atau ``ssl`` sebelum pemeriksaan pembaruan benar-benar dijalankan.
"""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from hilalone.updates.github_updater import (
        check_for_updates,
        compute_file_sha256,
        download_verified_installer,
        evaluate_release_for_update,
        fetch_latest_release,
        get_updates_dir,
        is_frozen_app,
        launch_installer,
        parse_release_payload,
        parse_sha256_digest,
        select_windows_installer_asset,
        verify_file_sha256,
    )
    from hilalone.updates.models import (
        DEFAULT_API_TIMEOUT_SEC,
        DEFAULT_DOWNLOAD_TIMEOUT_SEC,
        DownloadResult,
        GITHUB_LATEST_RELEASE_API_URL,
        GITHUB_NEW_ISSUE_URL,
        GITHUB_OWNER,
        GITHUB_RELEASES_PAGE_URL,
        GITHUB_REPO,
        INSTALLER_ASSET_EXTENSION,
        INSTALLER_ASSET_PREFIX,
        OFFICIAL_WEBSITE_URL,
        ReleaseAsset,
        ReleaseInfo,
        UpdateCancelledError,
        UpdateCheckResult,
        UpdateError,
        UpdateIntegrityError,
        UpdateNetworkError,
        UpdateNotFoundError,
        UpdateRateLimitError,
        UpdateStatus,
        UpdateTimeoutError,
    )
    from hilalone.updates.update_preferences import (
        AUTO_UPDATE_INTERVAL,
        AUTO_UPDATE_STARTUP_DELAY_MS,
        KEY_AUTO_UPDATE_CHECK_ENABLED,
        KEY_LAST_NOTIFIED_VERSION,
        KEY_LAST_UPDATE_CHECK,
        KEY_NEXT_UPDATE_REMINDER,
        REMINDER_DELAY_INTERVAL,
        UpdatePreferences,
        load_update_preferences,
        record_check_timestamp,
        record_notification_shown,
        save_update_preferences,
        should_run_automatic_check,
        should_show_update_notification,
        snooze_update_reminder,
    )
    from hilalone.updates.update_worker import UpdateWorker, UpdateWorkerMode
    from hilalone.updates.version import SemVer, is_newer_version, parse_version

_LAZY_EXPORTS: dict[str, tuple[str, str]] = {
    "check_for_updates": ("hilalone.updates.github_updater", "check_for_updates"),
    "compute_file_sha256": ("hilalone.updates.github_updater", "compute_file_sha256"),
    "download_verified_installer": ("hilalone.updates.github_updater", "download_verified_installer"),
    "evaluate_release_for_update": ("hilalone.updates.github_updater", "evaluate_release_for_update"),
    "fetch_latest_release": ("hilalone.updates.github_updater", "fetch_latest_release"),
    "get_updates_dir": ("hilalone.updates.github_updater", "get_updates_dir"),
    "is_frozen_app": ("hilalone.updates.github_updater", "is_frozen_app"),
    "launch_installer": ("hilalone.updates.github_updater", "launch_installer"),
    "parse_release_payload": ("hilalone.updates.github_updater", "parse_release_payload"),
    "parse_sha256_digest": ("hilalone.updates.github_updater", "parse_sha256_digest"),
    "select_windows_installer_asset": ("hilalone.updates.github_updater", "select_windows_installer_asset"),
    "verify_file_sha256": ("hilalone.updates.github_updater", "verify_file_sha256"),
    "DEFAULT_API_TIMEOUT_SEC": ("hilalone.updates.models", "DEFAULT_API_TIMEOUT_SEC"),
    "DEFAULT_DOWNLOAD_TIMEOUT_SEC": ("hilalone.updates.models", "DEFAULT_DOWNLOAD_TIMEOUT_SEC"),
    "DownloadResult": ("hilalone.updates.models", "DownloadResult"),
    "GITHUB_LATEST_RELEASE_API_URL": ("hilalone.updates.models", "GITHUB_LATEST_RELEASE_API_URL"),
    "GITHUB_NEW_ISSUE_URL": ("hilalone.updates.models", "GITHUB_NEW_ISSUE_URL"),
    "GITHUB_OWNER": ("hilalone.updates.models", "GITHUB_OWNER"),
    "GITHUB_RELEASES_PAGE_URL": ("hilalone.updates.models", "GITHUB_RELEASES_PAGE_URL"),
    "GITHUB_REPO": ("hilalone.updates.models", "GITHUB_REPO"),
    "INSTALLER_ASSET_EXTENSION": ("hilalone.updates.models", "INSTALLER_ASSET_EXTENSION"),
    "INSTALLER_ASSET_PREFIX": ("hilalone.updates.models", "INSTALLER_ASSET_PREFIX"),
    "OFFICIAL_WEBSITE_URL": ("hilalone.updates.models", "OFFICIAL_WEBSITE_URL"),
    "ReleaseAsset": ("hilalone.updates.models", "ReleaseAsset"),
    "ReleaseInfo": ("hilalone.updates.models", "ReleaseInfo"),
    "UpdateCancelledError": ("hilalone.updates.models", "UpdateCancelledError"),
    "UpdateCheckResult": ("hilalone.updates.models", "UpdateCheckResult"),
    "UpdateError": ("hilalone.updates.models", "UpdateError"),
    "UpdateIntegrityError": ("hilalone.updates.models", "UpdateIntegrityError"),
    "UpdateNetworkError": ("hilalone.updates.models", "UpdateNetworkError"),
    "UpdateNotFoundError": ("hilalone.updates.models", "UpdateNotFoundError"),
    "UpdateRateLimitError": ("hilalone.updates.models", "UpdateRateLimitError"),
    "UpdateStatus": ("hilalone.updates.models", "UpdateStatus"),
    "UpdateTimeoutError": ("hilalone.updates.models", "UpdateTimeoutError"),
    "AUTO_UPDATE_INTERVAL": ("hilalone.updates.update_preferences", "AUTO_UPDATE_INTERVAL"),
    "AUTO_UPDATE_STARTUP_DELAY_MS": ("hilalone.updates.update_preferences", "AUTO_UPDATE_STARTUP_DELAY_MS"),
    "KEY_AUTO_UPDATE_CHECK_ENABLED": ("hilalone.updates.update_preferences", "KEY_AUTO_UPDATE_CHECK_ENABLED"),
    "KEY_LAST_NOTIFIED_VERSION": ("hilalone.updates.update_preferences", "KEY_LAST_NOTIFIED_VERSION"),
    "KEY_LAST_UPDATE_CHECK": ("hilalone.updates.update_preferences", "KEY_LAST_UPDATE_CHECK"),
    "KEY_NEXT_UPDATE_REMINDER": ("hilalone.updates.update_preferences", "KEY_NEXT_UPDATE_REMINDER"),
    "REMINDER_DELAY_INTERVAL": ("hilalone.updates.update_preferences", "REMINDER_DELAY_INTERVAL"),
    "UpdatePreferences": ("hilalone.updates.update_preferences", "UpdatePreferences"),
    "load_update_preferences": ("hilalone.updates.update_preferences", "load_update_preferences"),
    "record_check_timestamp": ("hilalone.updates.update_preferences", "record_check_timestamp"),
    "record_notification_shown": ("hilalone.updates.update_preferences", "record_notification_shown"),
    "save_update_preferences": ("hilalone.updates.update_preferences", "save_update_preferences"),
    "should_run_automatic_check": ("hilalone.updates.update_preferences", "should_run_automatic_check"),
    "should_show_update_notification": ("hilalone.updates.update_preferences", "should_show_update_notification"),
    "snooze_update_reminder": ("hilalone.updates.update_preferences", "snooze_update_reminder"),
    "UpdateWorker": ("hilalone.updates.update_worker", "UpdateWorker"),
    "UpdateWorkerMode": ("hilalone.updates.update_worker", "UpdateWorkerMode"),
    "SemVer": ("hilalone.updates.version", "SemVer"),
    "is_newer_version": ("hilalone.updates.version", "is_newer_version"),
    "parse_version": ("hilalone.updates.version", "parse_version"),
}

__all__ = sorted(_LAZY_EXPORTS.keys())


def __getattr__(name: str) -> Any:
    target = _LAZY_EXPORTS.get(name)
    if target is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    mod_name, attr_name = target
    mod = importlib.import_module(mod_name)
    val = getattr(mod, attr_name)
    globals()[name] = val
    return val
