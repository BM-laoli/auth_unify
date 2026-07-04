import { useState } from 'react';
import { Routes, Route, useNavigate, useLocation, Navigate } from 'react-router-dom';
import { Layout, Menu, Button, theme } from 'antd';
import { UserOutlined, KeyOutlined, LogoutOutlined } from '@ant-design/icons';
import AdminInfo from '../components/AdminInfo';
import UserTable from '../components/UserTable';
import PermissionTable from '../components/PermissionTable';

const { Header, Sider, Content } = Layout;

export default function Dashboard() {
  const [collapsed, setCollapsed] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();
  const { token: { colorBgContainer } } = theme.useToken();

  const token = localStorage.getItem('admin_token');
  if (!token) {
    return <Navigate to="/admin/login" replace />;
  }

  // Admin must change default password before accessing CRUD
  const mustChange = localStorage.getItem('must_change_password') === 'true';
  if (mustChange) {
    return <Navigate to="/change-password" replace />;
  }

  const handleLogout = () => {
    localStorage.removeItem('admin_token');
    localStorage.removeItem('must_change_password');
    navigate('/admin/login');
  };

  const selectedKey = location.pathname.startsWith('/dashboard/permissions')
    ? 'permissions'
    : 'users';

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Sider collapsible collapsed={collapsed} onCollapse={setCollapsed}>
        <div style={{ height: 48, margin: 16, display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#fff', fontWeight: 'bold', fontSize: collapsed ? 14 : 18 }}>
          {collapsed ? 'AU' : 'auth-unify'}
        </div>
        <Menu
          theme="dark"
          mode="inline"
          selectedKeys={[selectedKey]}
          onClick={({ key }) => navigate(`/dashboard/${key}`)}
          items={[
            { key: 'users', icon: <UserOutlined />, label: '用户管理' },
            { key: 'permissions', icon: <KeyOutlined />, label: '权限管理' },
          ]}
        />
      </Sider>
      <Layout>
        <Header style={{ padding: '0 24px', background: colorBgContainer, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span style={{ fontWeight: 500 }}>管理后台</span>
          <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
            <AdminInfo />
            <Button type="text" icon={<LogoutOutlined />} onClick={handleLogout} danger>
              退出
            </Button>
          </div>
        </Header>
        <Content style={{ margin: 24, padding: 24, background: colorBgContainer, borderRadius: 8, minHeight: 280 }}>
          <Routes>
            <Route index element={<UserTable />} />
            <Route path="users" element={<UserTable />} />
            <Route path="permissions" element={<PermissionTable />} />
          </Routes>
        </Content>
      </Layout>
    </Layout>
  );
}
