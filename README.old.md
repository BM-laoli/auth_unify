# 这是什么

1.这是一个 authentication 的项目。提供下面的功能
1.1 默认管理员账号：joney，密码：123456 管理信息也可以修改
1.2 用户管理 (CRUD 密码也可以修改直接存储加密后的密码)
1.4 权限管理 其实就是 key-value 的形式，key 是权限的唯一标识，value 是权限的描述
1.5 不需要角色管理
1.6 提供统一的 auth reset api sdk
1.7 希望制作一个js版本的 login web page 做成 iframe，方便嵌入到其他系统中,支持回掉通过message 传递 登录结果，然后其他系统内中使用
后端的reset api sdk 来判断是否允许放行
1.8 技术栈 react（或者模板渲染也可以 看你吧） + python fastapi (MVC model Controller service + view ) + sqlite 
1.7 保存简单 - 保存简单