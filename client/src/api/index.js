import axios from 'axios';
import { message } from 'antd';

// Runtime-configurable API base.  Hosting pages can set:
//   window.__AUTH_UNIFY__ = { apiBase: 'https://auth_unify.iamjoney.com' };
// Defaults to '' → same-origin relative /api/... requests.
function getApiBase() {
  if (typeof window !== 'undefined' && window.__AUTH_UNIFY__?.apiBase) {
    return window.__AUTH_UNIFY__.apiBase;
  }
  return '';
}

const api = axios.create({
  baseURL: `${getApiBase()}/api`,
  timeout: 10000,
});

// Request interceptor: attach admin token
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('admin_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Response interceptor: unified error handling
api.interceptors.response.use(
  (response) => response,
  (error) => {
    const detail = error.response?.data?.detail;
    const errorMsg =
      detail?.error?.message || detail?.message || error.message || '请求失败';

    if (error.response?.status === 401) {
      localStorage.removeItem('admin_token');
      // Only redirect for admin-protected pages, not for public pages
      // like /login-user (iframe) or /admin/login where 401 is expected
      const isPublicPath =
        window.location.pathname === '/admin/login' ||
        window.location.pathname === '/login-user' ||
        window.location.pathname === '/change-password';
      if (!isPublicPath) {
        window.location.href = '/admin/login';
      }
    }

    message.error(errorMsg);
    return Promise.reject(error);
  }
);

export default api;
