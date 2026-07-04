/**
 * auth-unify Host SDK v0.1.0
 *
 * 用于外部宿主系统嵌入 auth-unify 登录 iframe 并接收登录结果。
 *
 * 引入方式：
 *   <script src="http://<auth-unify-host>:5173/sdk/auth-unify-host.js"></script>
 *
 * 全局 API：
 *   AuthUnify.init({ iframeOrigin, onSuccess, onFailure })
 *   AuthUnify.destroy()
 *
 * 示例见 docs/usage.md
 */
(function (global) {
  'use strict';

  var TYPE_SUCCESS = 'AUTH_LOGIN_SUCCESS';
  var TYPE_FAILURE = 'AUTH_LOGIN_FAILURE';
  var _handler = null;
  var _iframeOrigin = null;

  function _createHandler(onSuccess, onFailure) {
    return function (event) {
      // Validate origin
      if (_iframeOrigin && event.origin !== _iframeOrigin) {
        console.warn('[AuthUnify] Ignored message from untrusted origin:', event.origin);
        return;
      }

      var data = event.data;
      if (!data || !data.type) return;

      if (data.type === TYPE_SUCCESS && typeof onSuccess === 'function') {
        onSuccess(data.payload.token, data.payload.user);
      }

      if (data.type === TYPE_FAILURE && typeof onFailure === 'function') {
        onFailure(data.payload.error);
      }
    };
  }

  global.AuthUnify = {
    /**
     * Initialize the auth-unify host listener.
     *
     * @param {Object} opts
     * @param {string} opts.iframeOrigin  - expected origin of the auth-unify iframe (required)
     * @param {Function} opts.onSuccess   - callback(token, user)
     * @param {Function} opts.onFailure   - callback(error)
     */
    init: function (opts) {
      if (!opts || !opts.iframeOrigin) {
        console.error('[AuthUnify] init() requires iframeOrigin parameter for security.');
        return;
      }
      // Clean up previous listener
      if (_handler) {
        global.AuthUnify.destroy();
      }
      _iframeOrigin = opts.iframeOrigin;
      _handler = _createHandler(opts.onSuccess, opts.onFailure);
      global.addEventListener('message', _handler);
    },

    /** Remove the message listener. */
    destroy: function () {
      if (_handler) {
        global.removeEventListener('message', _handler);
        _handler = null;
        _iframeOrigin = null;
      }
    },

    /** Event type constants */
    EVENT_SUCCESS: TYPE_SUCCESS,
    EVENT_FAILURE: TYPE_FAILURE,
  };
})(window);
