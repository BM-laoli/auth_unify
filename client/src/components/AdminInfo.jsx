import { useState, useEffect } from 'react';
import { Button, Modal, Form, Input, Descriptions, message, Space, Typography } from 'antd';
import { EditOutlined, UserOutlined } from '@ant-design/icons';
import api from '../api';

const { Text } = Typography;

export default function AdminInfo() {
  const [admin, setAdmin] = useState(null);
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [form] = Form.useForm();

  const fetchProfile = async () => {
    try {
      const resp = await api.get('/admin/profile');
      setAdmin(resp.data);
    } catch {
      // handled by interceptor
    }
  };

  useEffect(() => { fetchProfile(); }, []);

  const handleEdit = () => {
    form.setFieldsValue({ username: admin?.username, password: '' });
    setOpen(true);
  };

  const handleSave = async (values) => {
    const payload = {};
    if (values.username && values.username !== admin?.username) payload.username = values.username;
    if (values.password) payload.password = values.password;
    if (Object.keys(payload).length === 0) {
      setOpen(false);
      return;
    }
    setLoading(true);
    try {
      await api.put('/admin/profile', payload);
      message.success('修改成功');
      setOpen(false);
      fetchProfile();
    } catch {
      // handled by interceptor
    } finally {
      setLoading(false);
    }
  };

  return (
    <>
      <Button type="text" icon={<UserOutlined />} onClick={handleEdit}>
        {admin?.username || '管理员'}
      </Button>
      <Modal title="管理员信息" open={open} onCancel={() => setOpen(false)} footer={null} destroyOnClose>
        {admin && (
          <Descriptions column={1} style={{ marginBottom: 16 }}>
            <Descriptions.Item label="用户名">{admin.username}</Descriptions.Item>
            <Descriptions.Item label="创建时间">
              {admin.created_at ? new Date(admin.created_at).toLocaleString() : '-'}
            </Descriptions.Item>
            <Descriptions.Item label="密码状态">
              <Text type={admin.must_change_password ? 'warning' : 'success'}>
                {admin.must_change_password ? '需修改' : '正常'}
              </Text>
            </Descriptions.Item>
          </Descriptions>
        )}
        <Form form={form} onFinish={handleSave} layout="vertical">
          <Form.Item name="username" label="用户名" rules={[{ min: 1, max: 50 }]}>
            <Input placeholder="留空则不修改" />
          </Form.Item>
          <Form.Item name="password" label="新密码" rules={[{ min: 6, message: '密码至少 6 个字符' }]}>
            <Input.Password placeholder="留空则不修改" />
          </Form.Item>
          <Form.Item style={{ marginBottom: 0, textAlign: 'right' }}>
            <Space>
              <Button onClick={() => setOpen(false)}>取消</Button>
              <Button type="primary" htmlType="submit" loading={loading}>保存</Button>
            </Space>
          </Form.Item>
        </Form>
      </Modal>
    </>
  );
}
