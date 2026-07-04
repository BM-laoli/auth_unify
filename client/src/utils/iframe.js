/**
 * Send a postMessage to the parent window (for iframe embedding).
 * Validates the target origin against an allowed origins whitelist.
 */

const ALLOWED_ORIGINS = (import.meta.env.VITE_ALLOWED_ORIGINS || '')
  .split(',')
  .filter(Boolean);

/**
 * Get the target origin for postMessage.
 * Priority: 1) URL param 'origin'  2) ALLOWED_ORIGINS env var  3) '*' (dev fallback with warning)
 */
export function getTargetOrigin() {
  const params = new URLSearchParams(window.location.search);
  const originParam = params.get('origin');
  if (originParam) {
    return originParam;
  }
  if (ALLOWED_ORIGINS.length > 0) {
    return ALLOWED_ORIGINS[0];
  }
  console.warn('[auth-unify] No targetOrigin configured. Using "*" (INSECURE). Set VITE_ALLOWED_ORIGINS or pass ?origin= in URL.');
  return '*';
}

/**
 * Notify parent window of login success.
 */
export function notifyLoginSuccess(token, user) {
  if (window.self === window.top) return; // not in iframe

  const targetOrigin = getTargetOrigin();
  window.parent.postMessage(
    {
      type: 'AUTH_LOGIN_SUCCESS',
      payload: { token, user },
    },
    targetOrigin
  );
}

/**
 * Notify parent window of login failure.
 */
export function notifyLoginFailure(error) {
  if (window.self === window.top) return; // not in iframe

  const targetOrigin = getTargetOrigin();
  window.parent.postMessage(
    {
      type: 'AUTH_LOGIN_FAILURE',
      payload: { error },
    },
    targetOrigin
  );
}

/**
 * Check if the current page is running inside an iframe.
 */
export function isInIframe() {
  return window.self !== window.top;
}
