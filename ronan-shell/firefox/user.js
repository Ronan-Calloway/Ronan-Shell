// ============================================================================
// RonanDrake Browser — Custom Theme + Privacy & Security Hardening (user.js)
// ============================================================================

// --- UI & Font Customization ---
user_pref("extensions.activeThemeID", "firefox-compact-dark@mozilla.org");
user_pref("widget.gtk.native-context-menus", false);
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

// --- Clean New Tab (no Pocket, no sponsored tiles/stories, no Mozilla promos) ---
user_pref("browser.newtabpage.activity-stream.feeds.section.topstories", false);
user_pref("browser.newtabpage.activity-stream.showSponsored", false);
user_pref("browser.newtabpage.activity-stream.showSponsoredTopSites", false);
user_pref("browser.newtabpage.activity-stream.feeds.telemetry", false);
user_pref("browser.newtabpage.activity-stream.telemetry", false);
user_pref("browser.newtabpage.activity-stream.default.sites", "");
user_pref("extensions.pocket.enabled", false);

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

// --- Tracking, Cookies & Fingerprinting Protection ---
user_pref("browser.contentblocking.category", "strict");
user_pref("network.cookie.cookieBehavior", 5); // Total Cookie Protection (dFPI)
user_pref("privacy.trackingprotection.enabled", true);
user_pref("privacy.trackingprotection.socialtracking.enabled", true);
user_pref("privacy.fingerprintingProtection", true);
user_pref("privacy.query_stripping.enabled", true);
user_pref("privacy.query_stripping.enabled.pbmode", true);
user_pref("privacy.globalprivacycontrol.enabled", true);

// --- HTTPS-Only & Network Leak Prevention ---
user_pref("dom.security.https_only_mode", true);
user_pref("dom.security.https_only_mode_ever_enabled", true);
user_pref("network.dns.disablePrefetch", true);
user_pref("network.dns.disablePrefetchFromHTTPS", true);
user_pref("network.prefetch-next", false);
user_pref("network.predictor.enabled", false);
user_pref("network.http.speculative-parallel-limit", 0);
user_pref("browser.urlbar.speculativeConnect.enabled", false);
user_pref("network.http.referer.XOriginTrimmingPolicy", 2);

// --- WebRTC IP Leak Protection (VPN-safe) ---
user_pref("media.peerconnection.ice.default_address_only", true);
user_pref("media.peerconnection.ice.no_host", true);
user_pref("media.peerconnection.ice.proxy_only_if_behind_proxy", true);

// --- Reduce Surface Area (Beacons, Battery API, Geolocation) ---
user_pref("beacon.enabled", false);
user_pref("dom.battery.enabled", false);
user_pref("geo.provider.use_geoclue", false);
user_pref("browser.send_pings", false);
user_pref("security.OCSP.require", false);

