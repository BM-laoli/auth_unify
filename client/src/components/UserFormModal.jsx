import { useEffect, useState } from 'react';
import { Button, Modal, Form, Input, Switch, message } from 'antd';
import api from '../api';

export default function UserFormModal({ open, user, changePwdUser, onClose, onSuccess }) {
  const [loading, setLoading] = useState(false);
  const [form] = Form.useForm();

  const isEdit = !!user;
  const isChangePwd = !!changePwdUser;
  const target = user || changePwdUser;

  useEffect(() => {
    if (open) {
      if (isChangePwd) {
        form.resetFields();
      } else if (isEdit) {
        form.setFieldsValue({
          username: user.username,
          email: user.email,
          is_active: user.is_active,
        });
      } else {
        form.resetFields();
      }
    }
  }, [open, isEdit, isChangePwd, user, form]);

  const handleSubmit = async (values) => {
    setLoading(true);
    try {
      if (isChangePwd) {
        await api.put(`/users/${target.id}/password`, { password: values.password });
        message.success('密码已修改');
      } else if (isEdit) {
        const payload = {};
        if (values.username !== user.username) payload.username = values.username;
        if (values.email !== (user.email || '')) payload.email = values.email || null;
        if (values.is_active !== user.is_active) payload.is_active = values.is_active;
        if (Object.keys(payload).length === 0) { onClose(); return; }
        await api.put(`/users/${user.id}`, payload);
        message.success('用户已更新');
      } else {
        await api.post('/users', values);
        message.success('用户已创建');
      }
      onSuccess();
      onClose();
    } catch {
      // handled by interceptor
    } finally {
      setLoading(false);
    }
  };

  const title = isChangePwd ? `修改密码 - ${target?.username}` : isEdit ? '编辑用户' : '新建用户';

  return (
    <Modal title={title} open={open} onCancel={onClose} footer={null} destroyOnClose>
      <Form form={form} onFinish={handleSubmit} layout="vertical">
        {isChangePwd ? (
          <Form.Item
            name="password"
            label="新密码"
            rules={[
              { required: true, message: '请输入新密码' },
              { min: 6, message: '密码至少 6 个字符' },
            ]}
          >
            <Input.Password placeholder="输入新密码" />
          </Form.Item>
        ) : (
          <>
            <Form.Item
              name="username"
              label="用户名"
              rules={[{ required: true, message: '请输入用户名' }, { max: 50 }]}
            >
              <Input placeholder="用户名" />
            </Form.Item>
            {!isEdit && (
              <Form.Item
                name="password"
                label="密码"
                rules={[
                  { required: true, message: '请输入密码' },
                  { min: 6, message: '密码至少 6 个字符' },
                ]}
              >
                <Input.Password placeholder="密码" />
              </Form.Item>
            )}
            <Form.Item name="email" label="邮箱" rules={[{ type: 'email', message: '邮箱格式不正确' }]}>
              <Input placeholder="选填" />
            </Form.Item>
            {isEdit && (
              <Form.Item name="is_active" label="启用状态" valuePropName="checked">
                <Switch />
              </Form.Item>
            )}
          </>
        )}
        <Form.Item style={{ marginBottom: 0, textAlign: 'right' }}>
          <Button onClick={onClose} style={{ marginRight: 8 }}>取消</Button>
          <Button type="primary" htmlType="submit" loading={loading}>
            {isChangePwd ? '确认修改' : isEdit ? '保存' : '创建'}
          </Button>
        </Form.Item>
      </Form>
    </Modal>
  );
}
