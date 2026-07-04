import { useState, useEffect, useCallback } from 'react';
import { Table, Button, Space, Tag, Popconfirm, message } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined, KeyOutlined } from '@ant-design/icons';
import api from '../api';
import UserFormModal from './UserFormModal';

export default function UserTable() {
  const [users, setUsers] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingUser, setEditingUser] = useState(null);
  const [changePwdUser, setChangePwdUser] = useState(null);

  const pageSize = 10;

  const fetchUsers = useCallback(async () => {
    setLoading(true);
    try {
      const resp = await api.get('/users', { params: { page, page_size: pageSize } });
      setUsers(resp.data.items);
      setTotal(resp.data.total);
    } catch {
      // handled by interceptor
    } finally {
      setLoading(false);
    }
  }, [page]);

  useEffect(() => { fetchUsers(); }, [fetchUsers]);

  const handleDelete = async (id) => {
    try {
      await api.delete(`/users/${id}`);
      message.success('用户已删除');
      fetchUsers();
    } catch { /* handled */ }
  };

  const columns = [
    { title: 'ID', dataIndex: 'id', width: 60 },
    { title: '用户名', dataIndex: 'username' },
    { title: '邮箱', dataIndex: 'email', render: (v) => v || '-' },
    {
      title: '状态',
      dataIndex: 'is_active',
      width: 100,
      render: (v) => v ? <Tag color="green">启用</Tag> : <Tag color="red">禁用</Tag>,
    },
    {
      title: '创建时间',
      dataIndex: 'created_at',
      width: 180,
      render: (v) => v ? new Date(v).toLocaleString() : '-',
    },
    {
      title: '操作',
      width: 240,
      render: (_, record) => (
        <Space>
          <Button size="small" icon={<EditOutlined />} onClick={() => { setEditingUser(record); setModalOpen(true); }}>
            编辑
          </Button>
          <Button size="small" icon={<KeyOutlined />} onClick={() => { setChangePwdUser(record); setModalOpen(true); }}>
            改密
          </Button>
          <Popconfirm title="确定删除此用户？" onConfirm={() => handleDelete(record.id)}>
            <Button size="small" danger icon={<DeleteOutlined />}>删除</Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }}>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => { setEditingUser(null); setChangePwdUser(null); setModalOpen(true); }}>
          新建用户
        </Button>
      </Space>
      <Table
        rowKey="id"
        columns={columns}
        dataSource={users}
        loading={loading}
        pagination={{
          current: page,
          pageSize,
          total,
          onChange: (p) => setPage(p),
          showTotal: (t) => `共 ${t} 条`,
        }}
      />
      <UserFormModal
        open={modalOpen}
        user={editingUser}
        changePwdUser={changePwdUser}
        onClose={() => { setModalOpen(false); setEditingUser(null); setChangePwdUser(null); }}
        onSuccess={fetchUsers}
      />
    </div>
  );
}
