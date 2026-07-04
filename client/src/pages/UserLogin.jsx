import { useState } from 'react';
import { Form, Input, Button, Card, Typography, message, Space, Alert } from 'antd';
import { UserOutlined, LockOutlined } from '@ant-design/icons';
import api from '../api';
import { notifyLoginSuccess, notifyLoginFailure, isInIframe } from '../utils/iframe';

const { Title, Text } = Typography;

export default function UserLogin() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const iframe = isInIframe();

  const onFinish = async (values) => {
    setLoading(true);
    setError(null);
    try {
      const resp = await api.post('/auth/login', values);
      const { token, user } = resp.data;

      if (iframe) {
        notifyLoginSuccess(token, user);
      } else {
        message.success(`登录成功，欢迎 ${user.username}`);
      }
    } catch (err) {
      const detail = err.response?.data?.detail;
      const errorData = detail?.error || { code: 'UNKNOWN', message: '登录失败' };

      if (iframe) {
        notifyLoginFailure(errorData);
      }
      setError(errorData.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{
      display: 'flex',
      justifyContent: 'center',
      alignItems: 'center',
      minHeight: iframe ? '100%' : '100vh',
      background: iframe ? 'transparent' : '#f0f2f5',
      padding: iframe ? 0 : 24,
    }}>
      <Card
        style={{ width: iframe ? '100%' : 380, maxWidth: 400 }}
        bordered={!iframe}
        styles={iframe ? { body: { padding: '16px 24px' } } : {}}
      >
        <Space direction="vertical" size="middle" style={{ width: '100%' }}>
          <div style={{ textAlign: 'center' }}>
            <Title level={4} style={{ margin: 0 }}>用户登录</Title>
          </div>

          {error && <Alert message={error} type="error" showIcon closable onClose={() => setError(null)} />}

          <Form onFinish={onFinish} size="large">
            <Form.Item name="username" rules={[{ required: true, message: '请输入用户名' }]}>
              <Input prefix={<UserOutlined />} placeholder="用户名" />
            </Form.Item>
            <Form.Item name="password" rules={[{ required: true, message: '请输入密码' }]}>
              <Input.Password prefix={<LockOutlined />} placeholder="密码" />
            </Form.Item>
            <Form.Item style={{ marginBottom: 0 }}>
              <Button type="primary" htmlType="submit" loading={loading} block>
                登录
              </Button>
            </Form.Item>
          </Form>
        </Space>
      </Card>
    </div>
  );
}
