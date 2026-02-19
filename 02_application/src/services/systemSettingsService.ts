/**
 * System Settings Service - Manages frontend configuration stored in backend
 * Handles backend URL configuration that's shared across all users
 */

export interface SlackSettings {
  slack_enabled: boolean;
  slack_webhook_url: string | null;
  slack_channel: string;
  slack_notify_alerts: boolean;
  slack_notify_actions: boolean;
  slack_notify_critical_only: boolean;
}

export interface SystemSettings extends Partial<SlackSettings> {
  backend_api_url: string | null;
}

export interface SlackStatus {
  enabled: boolean;
  channel: string | null;
  notify_alerts: boolean;
  notify_actions: boolean;
  critical_only: boolean;
  config_source: 'database' | 'environment' | 'none';
  message: string;
}

class SystemSettingsService {
  private static STORAGE_KEY = 'noc_backend_url';
  private settings: SystemSettings | null = null;
  private defaultBackendUrl: string;

  constructor() {
    // Determine the default backend URL:
    // 1. If VITE_API_BASE_URL is set, use it (with HTTPS upgrade if needed)
    // 2. Otherwise fall back to empty string (user must configure via setup page)
    const envUrl = import.meta.env.VITE_API_BASE_URL as string | undefined;
    const isHttps = typeof window !== 'undefined' && window.location.protocol === 'https:';

    if (envUrl) {
      if (isHttps && envUrl.startsWith('http://')) {
        this.defaultBackendUrl = envUrl.replace('http://', 'https://');
      } else {
        this.defaultBackendUrl = envUrl;
      }
    } else {
      this.defaultBackendUrl = '';
    }

    // Restore backend URL from localStorage so it survives page refresh
    const savedUrl = this._loadUrlFromStorage();
    if (savedUrl) {
      this.settings = { backend_api_url: savedUrl };
    }

    console.log('SystemSettingsService initialized, backend URL:', this.getBackendUrl() || '(not configured)');
  }

  private _loadUrlFromStorage(): string | null {
    try {
      return localStorage.getItem(SystemSettingsService.STORAGE_KEY);
    } catch {
      return null;
    }
  }

  private _saveUrlToStorage(url: string): void {
    try {
      localStorage.setItem(SystemSettingsService.STORAGE_KEY, url);
    } catch {
      // localStorage may be unavailable (private browsing, quota, etc.)
    }
  }

  /**
   * Check if a backend URL has been configured (via env var, settings, or localStorage).
   * An empty URL is still valid — it means "use relative paths" for co-hosted deployments.
   * Returns false only when we know a separate URL is needed but hasn't been provided yet.
   */
  isBackendConfigured(): boolean {
    // Always return true: empty string = relative URL (co-hosted/proxied),
    // non-empty string = explicit URL. Both are valid starting points.
    return true;
  }

  /**
   * Returns true if the user has explicitly set a backend URL (not using relative default).
   */
  hasExplicitUrl(): boolean {
    return this.getBackendUrl() !== '';
  }

  /**
   * Get the current backend API URL.
   * Priority: backend settings > .env default
   */
  getBackendUrl(): string {
    let url = '';
    if (this.settings?.backend_api_url) {
      url = this.settings.backend_api_url;
    }
    if (!url) {
      url = this.defaultBackendUrl;
    }
    // Strip trailing slashes to avoid double-slash in constructed URLs
    return url.replace(/\/+$/, '');
  }

  /**
   * Load system settings from backend
   */
  async loadSettings(): Promise<SystemSettings | null> {
    try {
      console.log('🔧 Loading system settings from backend...');

      // Use resolved URL (includes CML auto-detection and localStorage override)
      const response = await fetch(`${this.getBackendUrl()}/api/v1/system/settings`);

      if (!response.ok) {
        if (response.status === 404) {
          console.log('⚠️ No system settings found in backend (using defaults)');
          return null;
        }
        throw new Error(`HTTP ${response.status}: ${await response.text()}`);
      }

      this.settings = await response.json();
      if (this.settings?.backend_api_url) {
        this._saveUrlToStorage(this.settings.backend_api_url);
      }
      console.log('✅ Loaded system settings from backend');
      return this.settings;
    } catch (error) {
      console.log('⚠️ Could not load system settings, using defaults:', error);
      return null;
    }
  }

  /**
   * Save system settings to backend
   */
  async saveSettings(settings: SystemSettings): Promise<boolean> {
    try {
      console.log('💾 Saving system settings to backend...');

      // When saving a new backend URL and the current URL is empty (initial
      // setup / Cloudera deployment), use the new URL for this request so we
      // don't send the POST to a relative path that has no backend behind it.
      let targetUrl = this.getBackendUrl();
      if (!targetUrl && settings.backend_api_url) {
        targetUrl = settings.backend_api_url.replace(/\/+$/, '');
      }

      const response = await fetch(`${targetUrl}/api/v1/system/settings`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(settings),
      });

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${await response.text()}`);
      }

      this.settings = await response.json();
      if (this.settings?.backend_api_url) {
        this._saveUrlToStorage(this.settings.backend_api_url);
      }
      console.log('✅ System settings saved to backend');
      return true;
    } catch (error) {
      console.error('❌ Failed to save system settings:', error);
      return false;
    }
  }

  /**
   * Get current settings
   */
  getSettings(): SystemSettings | null {
    return this.settings;
  }

  /**
   * Get default backend URL (from .env)
   */
  getDefaultBackendUrl(): string {
    return this.defaultBackendUrl;
  }

  /**
   * Get Slack integration status
   */
  async getSlackStatus(): Promise<SlackStatus | null> {
    try {
      const response = await fetch(`${this.getBackendUrl()}/api/v1/slack/status`);
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }
      return await response.json();
    } catch (error) {
      console.error('Failed to get Slack status:', error);
      return null;
    }
  }

  /**
   * Test Slack connection by sending a test message
   */
  async testSlackConnection(): Promise<{ success: boolean; message: string }> {
    try {
      const response = await fetch(`${this.getBackendUrl()}/api/v1/slack/test`, {
        method: 'POST',
      });

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({ detail: 'Unknown error' }));
        return {
          success: false,
          message: errorData.detail || `HTTP ${response.status}`,
        };
      }

      const data = await response.json();
      return {
        success: true,
        message: data.message || 'Test notification sent successfully!',
      };
    } catch (error) {
      return {
        success: false,
        message: error instanceof Error ? error.message : 'Connection failed',
      };
    }
  }
}

// Singleton instance
export const systemSettingsService = new SystemSettingsService();
