/**
 * auth-unify Host-Side Integration Helper
 *
 * 宿主页面嵌入 iframe 登录后，用此工具监听 postMessage 回调。
 *
 * 用法：
 *   import { listenAuthMessages } from '../utils/iframe-host';
 *   const cleanup = listenAuthMessages({
 *     onSuccess: (token, user) => { ... },
 *     onFailure: (error) => { ... },
 *   });
 *   // 组件卸载时调用 cleanup() 移除监听
 */

const MESSAGE_TYPE_SUCCESS = 'AUTH_LOGIN_SUCCESS';
const MESSAGE_TYPE_FAILURE = 'AUTH_LOGIN_FAILURE';

/**
 * Listen for auth-unify iframe postMessage events.
 *
 * @param {Object} opts
 * @param {string} opts.iframeOrigin  - expected origin of the iframe (e.g. "http://localhost:5173")
 * @param {Function} opts.onSuccess   - called with (token, user) on AUTH_LOGIN_SUCCESS
 * @param {Function} opts.onFailure   - called with (error) on AUTH_LOGIN_FAILURE
 * @returns {Function} cleanup function to remove the listener
 */
export function listenAuthMessages({ iframeOrigin, onSuccess, onFailure }) {
  function handler(event) {
    // 1. Validate origin — NEVER trust the message without origin check
    if (iframeOrigin && event.origin !== iframeOrigin) {
      console.warn('[auth-unify-host] Ignored message from untrusted origin:', event.origin);
      return;
    }

    const { type, payload } = event.data || {};

    if (type === MESSAGE_TYPE_SUCCESS && onSuccess) {
      onSuccess(payload.token, payload.user);
    }

    if (type === MESSAGE_TYPE_FAILURE && onFailure) {
      onFailure(payload.error);
    }
  }

  window.addEventListener('message', handler);
  return () => window.removeEventListener('message', handler);
}

export { MESSAGE_TYPE_SUCCESS, MESSAGE_TYPE_FAILURE };
