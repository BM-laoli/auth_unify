import { useState, useEffect, useCallback } from 'react';
import { Table, Button, Space, Select, Popconfirm, message } from 'antd';
import { PlusOutlined, DeleteOutlined } from '@ant-design/icons';
import api from '../api';
import PermissionFormModal from './PermissionFormModal';

export default function PermissionTable() {
  const [permissions, setPermissions] = useState([]);
  const [loading, setLoading] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingPerm, setEditingPerm] = useState(null);

  const fetchPermissions = useCallback(async () => {
    setLoading(true);
    try {
      const resp = await api.get('/permissions');
      setPermissions(resp.data);
    } catch {
      // handled by interceptor
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { fetchPermissions(); }, [fetchPermissions]);

  const handleDelete = async (id) => {
    try {
      await api.delete(`/permissions/${id}`);
      message.success('权限已删除');
      fetchPermissions();
    } catch { /* handled */ }
  };

  const columns = [
    { title: 'ID', dataIndex: 'id', width: 60 },
    { title: '用户 ID', dataIndex: 'user_id', width: 80 },
    {
      title: '系统标识',
      dataIndex: 'system_key',
      render: (v) => <code>{v}</code>,
    },
    {
      title: '权限级别',
      dataIndex: 'access_level',
      width: 150,
      render: (v, record) => (
        <Select
          value={v}
          size="small"
          style={{ width: 120 }}
          onChange={async (newLevel) => {
            try {
              await api.put(`/permissions/${record.id}`, { access_level: newLevel });
              message.success('已更新');
              fetchPermissions();
            } catch { /* handled */ }
          }}
          options={[
            { value: 'read', label: 'read' },
            { value: 'write', label: 'write' },
            { value: 'admin', label: 'admin' },
          ]}
        />
      ),
    },
    {
      title: '操作',
      width: 80,
      render: (_, record) => (
        <Popconfirm title="确定删除此权限？" onConfirm={() => handleDelete(record.id)}>
          <Button size="small" danger icon={<DeleteOutlined />} />
        </Popconfirm>
      ),
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }}>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => { setEditingPerm(null); setModalOpen(true); }}>
          新建权限
        </Button>
      </Space>
      <Table
        rowKey="id"
        columns={columns}
        dataSource={permissions}
        loading={loading}
        pagination={{ pageSize: 20, showTotal: (t) => `共 ${t} 条` }}
      />
      <PermissionFormModal
        open={modalOpen}
        permission={editingPerm}
        onClose={() => { setModalOpen(false); setEditingPerm(null); }}
        onSuccess={fetchPermissions}
      />
    </div>
  );
}
