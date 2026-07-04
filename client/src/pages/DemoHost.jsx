import { useState, useEffect, useRef } from 'react';
import { Card, Typography, Input, Button, Space, Tag, Alert, Descriptions, Divider } from 'antd';
import { listenAuthMessages } from '../utils/iframe-host';

const { Title, Text, Paragraph } = Typography;

/**
 * DemoHost — 演示如何作为宿主系统嵌入 auth-unify 登录 iframe。
 *
 * 运行时配置（在宿主页面 <script> 中设置）：
 *   window.__AUTH_UNIFY__ = {
 *     authOrigin: 'https://auth_unify.iamjoney.com',  // auth 服务所在域名
 *   };
 *
 * 未设置时默认同源（dev / Docker 单域名部署）。
 */
function getAuthOrigin() {
  if (typeof window !== 'undefined' && window.__AUTH_UNIFY__?.authOrigin) {
    return window.__AUTH_UNIFY__.authOrigin;
  }
  return window.location.origin; // same-origin default
}

export default function DemoHost() {
  const authOrigin = getAuthOrigin();
  const [iframeKey, setIframeKey] = useState(0);
  const [authResult, setAuthResult] = useState(null);
  const cleanupRef = useRef(null);
  const iframeSrc = `${authOrigin}/login-user?origin=${encodeURIComponent(window.location.origin)}`;

  // Listen for postMessage from the iframe — validates origin in cross-origin setups
  useEffect(() => {
    cleanupRef.current = listenAuthMessages({
      iframeOrigin: authOrigin, // origin of the IFRAME, not the host page
      onSuccess: (token, user) => {
        setAuthResult({ type: 'success', token, user });
      },
      onFailure: (error) => {
        setAuthResult({ type: 'failure', error });
      },
    });

    return () => {
      if (cleanupRef.current) cleanupRef.current();
    };
  }, [authOrigin]);

  const handleReset = () => {
    setAuthResult(null);
    setIframeKey((k) => k + 1);
  };

  return (
    <div style={{ maxWidth: 800, margin: '0 auto', padding: 24 }}>
      <Title level={3}>auth-unify iframe 集成演示</Title>

      <Alert
        type="info"
        showIcon
        message="此页面模拟宿主系统嵌入 auth-unify 登录 iframe 的场景"
        description="左侧是嵌入的登录 iframe，右侧是宿主收到的 postMessage 回调结果。生产环境中将 iframe 的 src 替换为实际部署地址，并设置正确的 origin 参数。"
        style={{ marginBottom: 24 }}
      />

      <div style={{ display: 'flex', gap: 24, flexWrap: 'wrap' }}>
        {/* --- IFrame panel --- */}
        <Card title="🔐 登录 iframe" style={{ flex: 1, minWidth: 300 }}>
          <Paragraph type="secondary" style={{ marginBottom: 12 }}>
            src: <Text code>{iframeSrc}</Text>
          </Paragraph>
          <div
            style={{
              border: '1px solid #d9d9d9',
              borderRadius: 6,
              overflow: 'hidden',
              height: 320,
            }}
          >
            <iframe
              key={iframeKey}
              src={iframeSrc}
              title="auth-unify login"
              style={{ width: '100%', height: '100%', border: 'none' }}
            />
          </div>
        </Card>

        {/* --- Result panel --- */}
        <Card
          title="📨 postMessage 回调"
          style={{ flex: 1, minWidth: 300 }}
          extra={
            <Button size="small" onClick={handleReset}>
              重置
            </Button>
          }
        >
          {authResult === null && (
            <Paragraph type="secondary">
              等待用户在左侧 iframe 中登录...
              <br />
              登录成功或失败后，结果将显示在此处。
            </Paragraph>
          )}

          {authResult?.type === 'success' && (
            <div>
              <Tag color="success">AUTH_LOGIN_SUCCESS</Tag>
              <Divider />
              <Descriptions column={1} size="small" bordered>
                <Descriptions.Item label="Token">
                  <Text code ellipsis style={{ maxWidth: 200 }}>
                    {authResult.token?.substring(0, 40)}...
                  </Text>
                </Descriptions.Item>
                <Descriptions.Item label="User ID">{authResult.user?.id}</Descriptions.Item>
                <Descriptions.Item label="Username">{authResult.user?.username}</Descriptions.Item>
                <Descriptions.Item label="Email">{authResult.user?.email || '—'}</Descriptions.Item>
              </Descriptions>
              <Divider />
              <Paragraph type="secondary">
                宿主系统现在可以将此 token 发送到自己的后端，后端调用{' '}
                <Text code>GET /api/auth/verify</Text> 验证 token 有效性。
              </Paragraph>
            </div>
          )}

          {authResult?.type === 'failure' && (
            <div>
              <Tag color="error">AUTH_LOGIN_FAILURE</Tag>
              <Divider />
              <Descriptions column={1} size="small" bordered>
                <Descriptions.Item label="Error Code">{authResult.error?.code}</Descriptions.Item>
                <Descriptions.Item label="Message">{authResult.error?.message}</Descriptions.Item>
              </Descriptions>
              <Divider />
              <Paragraph type="secondary">
                宿主可自行决定如何处理——展示错误提示、记录日志、或忽略。
              </Paragraph>
            </div>
          )}
        </Card>
      </div>

      {/* --- Integration code snippet --- */}
      <Card title="📋 宿主集成代码" style={{ marginTop: 24 }}>
        <Paragraph>以下是在宿主系统中嵌入 iframe 登录的最小示例：</Paragraph>
        <pre
          style={{
            background: '#1e1e1e',
            color: '#d4d4d4',
            padding: 16,
            borderRadius: 6,
            fontSize: 13,
            overflow: 'auto',
          }}
        >{`<!-- 1. 在宿主页面设置运行时配置 -->
<script>
  window.__AUTH_UNIFY__ = {
    authOrigin: 'https://auth_unify.iamjoney.com',
  };
</script>

<!-- 2. HTML: 嵌入 iframe（?origin= 告诉它回传给谁） -->
<iframe
  src="https://auth_unify.iamjoney.com/login-user?origin=https://你的域名"
  title="登录"
  style="width:400px;height:320px;border:none;"
></iframe>

<script>
// 3. JS: 监听 postMessage
const AUTH_ORIGIN = 'https://auth_unify.iamjoney.com'; // iframe 所在域名

window.addEventListener('message', (event) => {
  // ⚠️ 必须校验 origin！防止恶意页面伪造消息
  if (event.origin !== AUTH_ORIGIN) return;

  const { type, payload } = event.data;

  if (type === 'AUTH_LOGIN_SUCCESS') {
    const { token, user } = payload;
    console.log('登录成功:', user.username);
    // → 将 token 发送到自己的后端保存
    // → fetch('/api/save-token', { method:'POST', body: JSON.stringify({token}) })
  }

  if (type === 'AUTH_LOGIN_FAILURE') {
    const { error } = payload;
    console.error('登录失败:', error.message);
  }
});
</script>

<!-- 4. 或者使用 auth-unify 提供的轻量 SDK（可选） -->
<script src="https://auth_unify.iamjoney.com/sdk/auth-unify-host.js"></script>
<script>
AuthUnify.init({
  iframeOrigin: 'https://auth_unify.iamjoney.com',
  onSuccess: (token, user) => { /* ... */ },
  onFailure: (error)   => { /* ... */ },
});
</script>`}</pre>
      </Card>
    </div>
  );
}
