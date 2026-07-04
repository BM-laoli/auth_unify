import { useState } from 'react';
import { useNavigate, Navigate } from 'react-router-dom';
import { Form, Input, Button, Card, Typography, message, Space } from 'antd';
import { UserOutlined, LockOutlined } from '@ant-design/icons';
import api from '../api';

const { Title, Text } = Typography;

export default function AdminLogin() {
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();

  // Already logged in → redirect to the right page
  const existingToken = localStorage.getItem('admin_token');
  if (existingToken) {
    const mustChange = localStorage.getItem('must_change_password') === 'true';
    return <Navigate to={mustChange ? '/change-password' : '/dashboard'} replace />;
  }

  const onFinish = async (values) => {
    setLoading(true);
    try {
      const resp = await api.post('/admin/login', values);
      const { token, must_change_password } = resp.data;
      localStorage.setItem('admin_token', token);
      localStorage.setItem('must_change_password', String(must_change_password));
      message.success('登录成功');
      if (must_change_password) {
        navigate('/change-password');
      } else {
        navigate('/dashboard');
      }
    } catch {
      // error handled by interceptor
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', minHeight: '100vh', background: '#f0f2f5' }}>
      <Card style={{ width: 400 }}>
        <Space direction="vertical" size="large" style={{ width: '100%' }}>
          <div style={{ textAlign: 'center' }}>
            <Title level={3}>auth-unify</Title>
            <Text type="secondary">管理员登录</Text>
          </div>
          <Form onFinish={onFinish} size="large">
            <Form.Item name="username" rules={[{ required: true, message: '请输入用户名' }]}>
              <Input prefix={<UserOutlined />} placeholder="用户名" />
            </Form.Item>
            <Form.Item name="password" rules={[{ required: true, message: '请输入密码' }]}>
              <Input.Password prefix={<LockOutlined />} placeholder="密码" />
            </Form.Item>
            <Form.Item>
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
