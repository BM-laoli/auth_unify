import { useEffect, useState } from 'react';
import { Modal, Form, Input, InputNumber, Select, message, Button } from 'antd';
import api from '../api';

export default function PermissionFormModal({ open, permission, onClose, onSuccess }) {
  const [loading, setLoading] = useState(false);
  const [form] = Form.useForm();

  useEffect(() => {
    if (open) {
      form.resetFields();
    }
  }, [open, form]);

  const handleSubmit = async (values) => {
    setLoading(true);
    try {
      await api.post('/permissions', values);
      message.success('权限已创建');
      onSuccess();
      onClose();
    } catch {
      // handled by interceptor
    } finally {
      setLoading(false);
    }
  };

  return (
    <Modal title="新建权限" open={open} onCancel={onClose} footer={null} destroyOnClose>
      <Form form={form} onFinish={handleSubmit} layout="vertical">
        <Form.Item name="user_id" label="用户 ID" rules={[{ required: true, message: '请输入用户 ID' }]}>
          <InputNumber min={1} style={{ width: '100%' }} placeholder="用户 ID" />
        </Form.Item>
        <Form.Item
          name="system_key"
          label="系统标识"
          rules={[{ required: true, message: '请输入系统标识' }, { max: 100 }]}
        >
          <Input placeholder="例如: erp, crm, oa" />
        </Form.Item>
        <Form.Item name="access_level" label="权限级别" initialValue="read">
          <Select
            options={[
              { value: 'read', label: 'read — 只读' },
              { value: 'write', label: 'write — 读写' },
              { value: 'admin', label: 'admin — 管理员' },
            ]}
          />
        </Form.Item>
        <Form.Item style={{ marginBottom: 0, textAlign: 'right' }}>
          <Button onClick={onClose} style={{ marginRight: 8 }}>取消</Button>
          <Button type="primary" htmlType="submit" loading={loading}>创建</Button>
        </Form.Item>
      </Form>
    </Modal>
  );
}
