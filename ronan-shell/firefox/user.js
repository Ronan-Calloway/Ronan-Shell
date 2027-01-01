// ============================================================================
// RonanDrake Browser — Custom Theme + High-Security & Privacy Hardening (user.js)
// ============================================================================

// --- UI & Font Customization ---
user_pref("extensions.activeThemeID", "firefox-compact-dark@mozilla.org");
user_pref("widget.gtk.native-context-menus", true);
user_pref("browser.theme.toolbar-theme", 0);
user_pref("browser.theme.content-theme", 0);
user_pref("ui.systemUsesDarkTheme", 1);
user_pref("font.name.sans-serif.x-western", "Departure Mono");
user_pref("font.name.monospace.x-western", "Departure Mono");
user_pref("toolkit.legacyUserProfileCustomizations.stylesheets", true);
user_pref("svg.context-properties.content.enabled", true);
user_pref("browser.compactmode.show", true);
user_pref("browser.startup.page", 1);
user_pref("browser.startup.homepage", "file:///home/ronancalloway/.config/ronan-shell/firefox/startpage/index.html");

// --- Clean New Tab & Disable Mozilla Promos / CFR / Nimbus ---
user_pref("browser.newtabpage.activity-stream.feeds.section.topstories", false);
user_pref("browser.newtabpage.activity-stream.showSponsored", false);
user_pref("browser.newtabpage.activity-stream.showSponsoredTopSites", false);
user_pref("browser.newtabpage.activity-stream.feeds.telemetry", false);
user_pref("browser.newtabpage.activity-stream.telemetry", false);
user_pref("browser.newtabpage.activity-stream.default.sites", "");
user_pref("browser.newtabpage.activity-stream.asrouter.userprefs.cfr.addons", false);
user_pref("browser.newtabpage.activity-stream.asrouter.userprefs.cfr.features", false);
user_pref("extensions.pocket.enabled", false);
user_pref("messaging-system.rsexperimentloader.enabled", false);

// --- Disable Mozilla Telemetry, Studies & Crash Reporting ---
user_pref("toolkit.telemetry.enabled", false);
user_pref("toolkit.telemetry.unified", false);
user_pref("toolkit.telemetry.archive.enabled", false);
user_pref("toolkit.telemetry.newProfilePing.enabled", false);
user_pref("toolkit.telemetry.shutdownPingSender.enabled", false);
user_pref("toolkit.telemetry.updatePing.enabled", false);
user_pref("toolkit.telemetry.bhrPing.enabled", false);
user_pref("toolkit.telemetry.firstShutdownPing.enabled", false);
user_pref("datareporting.healthreport.uploadEnabled", false);
user_pref("datareporting.policy.dataSubmissionEnabled", false);
user_pref("app.shield.optoutstudies.enabled", false);
user_pref("app.normandy.enabled", false);
user_pref("breakpad.reportURL", "");
user_pref("browser.tabs.crashReporting.sendReport", false);
user_pref("browser.discovery.enabled", false);

// --- Tracking, Cookies, Containers & Fingerprinting Protection ---
user_pref("browser.contentblocking.category", "strict");
user_pref("network.cookie.cookieBehavior", 5); // Total Cookie Protection (dFPI)
user_pref("privacy.trackingprotection.enabled", true);
user_pref("privacy.trackingprotection.socialtracking.enabled", true);
user_pref("privacy.fingerprintingProtection", true);
user_pref("privacy.query_stripping.enabled", true);
user_pref("privacy.query_stripping.enabled.pbmode", true);
user_pref("privacy.globalprivacycontrol.enabled", true);
user_pref("privacy.partition.network_state", true);
user_pref("privacy.userContext.enabled", true); // Container Tabs
user_pref("privacy.userContext.ui.enabled", true);

// --- HTTPS-Only, DNS-over-HTTPS (Quad9) & Network Leak Prevention ---
user_pref("dom.security.https_only_mode", true);
user_pref("dom.security.https_only_mode_ever_enabled", true);
user_pref("network.trr.mode", 3); // Strict DoH (Max Protection, no silent fallback to ISP DNS)
user_pref("network.trr.uri", "https://dns.quad9.net/dns-query");
user_pref("network.trr.custom_uri", "https://dns.quad9.net/dns-query");
user_pref("network.trr.bootstrapAddr", "9.9.9.9");
user_pref("network.trr.excluded-domains", "ts.net"); // Preserve Tailscale MagicDNS under strict DoH
user_pref("network.dns.disablePrefetch", true);
user_pref("network.dns.disablePrefetchFromHTTPS", true);
user_pref("network.prefetch-next", false);
user_pref("network.predictor.enabled", false);
user_pref("network.http.speculative-parallel-limit", 0);
user_pref("browser.urlbar.speculativeConnect.enabled", false);
user_pref("network.http.referer.XOriginTrimmingPolicy", 2);
user_pref("network.IDN_show_punycode", true); // Prevent homograph phishing

// --- Disable Live Search Suggestions & Form History Leaks ---
user_pref("browser.search.suggest.enabled", false);
user_pref("browser.urlbar.suggest.searches", false);
user_pref("browser.formfill.enable", false);

// --- WebRTC IP Leak Protection (VPN-safe) ---
user_pref("media.peerconnection.ice.default_address_only", true);
user_pref("media.peerconnection.ice.no_host", true);
user_pref("media.peerconnection.ice.proxy_only_if_behind_proxy", true);

// --- Safe Browsing Privacy, PDF JS, Sandboxing & Session Destruction ---
user_pref("network.proxy.type", 5); // Start with Tor OFF (toggle via toolbar button)
user_pref("fission.autostart", true); // Strict per-site/tab process isolation
user_pref("browser.download.always_ask_before_handling_new_types", true);
user_pref("browser.download.start_downloads_in_tmp_dir", true);
user_pref("dom.disable_open_during_load", true);
user_pref("security.fileuri.strict_origin_policy", true);
user_pref("security.remote_settings.crlite_filters.enabled", true);
user_pref("privacy.sanitize.sanitizeOnShutdown", false);
user_pref("privacy.clearOnShutdown_v2.cookiesAndStorage", false);
user_pref("privacy.clearOnShutdown.cookies", false);
user_pref("privacy.clearOnShutdown.offlineApps", false);
user_pref("privacy.clearOnShutdown.sessions", false);
user_pref("browser.safebrowsing.downloads.remote.enabled", false);
user_pref("pdfjs.enableScripting", false);
user_pref("beacon.enabled", false);
user_pref("dom.battery.enabled", false);
user_pref("geo.enabled", false);
user_pref("geo.provider.use_geoclue", false);
user_pref("browser.send_pings", false);
user_pref("permissions.default.desktop-notification", 2);
user_pref("permissions.default.geo", 2);
user_pref("security.OCSP.require", false);

// --- Disable Mozilla Ad-Attribution (PPA) & Built-in ML/AI ---
user_pref("dom.private-attribution.submission.enabled", false);
user_pref("browser.ml.enable", false);
user_pref("browser.ml.chat.enabled", false);

// --- Strict TLS, Mixed Content & Phishing UI Hardening ---
user_pref("dom.security.https_only_mode_send_http_background_request", false);
user_pref("security.ssl.require_safe_negotiation", true);
user_pref("security.ssl.treat_unsafe_negotiation_as_broken", true);
user_pref("security.cert_pinning.enforcement_level", 2);
user_pref("network.auth.subresource-http-auth-allow", 1);
user_pref("security.mixed_content.block_display_content", true);
user_pref("browser.urlbar.trimURLs", false);

// --- Lightweight UI, Wayland Drag Responsiveness & Battery Tuning (Session-Safe) ---
user_pref("accessibility.force_disabled", 1);
user_pref("browser.tabs.animate", false);
user_pref("browser.tabs.hoverPreview.enabled", false);
user_pref("toolkit.cosmeticAnimations.enabled", false);
user_pref("ui.prefersReducedMotion", 1);
user_pref("browser.sessionstore.interval", 60000);
user_pref("browser.sessionstore.max_tabs_undo", 10);
