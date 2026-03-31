import { Layout, Menu, Button, Typography } from 'antd';
import { PlusOutlined, SettingOutlined, CompassOutlined } from '@ant-design/icons';
import AssistantRuntimeSurface from '../features/agent/AssistantRuntimeSurface';
import { StatusBar } from './StatusBar';
import './ChatLayout.css';

const { Sider, Content } = Layout;
const { Title, Text } = Typography;

export function ChatLayout() {
  return (
    <Layout className="chat-layout-wrapper">
      <Sider 
        width={260} 
        theme="light" 
        className="chat-sider"
      >
        <div className="sider-header">
          <Button 
            type="text" 
            block 
            icon={<PlusOutlined />} 
            className="new-chat-btn"
          >
            New Chat
          </Button>
        </div>
        
        <div className="sider-content">
          <div className="sider-section">
            <Text className="sider-section-title">Recent</Text>
            <Menu
              mode="inline"
              inlineIndent={16}
              defaultSelectedKeys={['1']}
              className="chat-history-menu"
              items={[
                {
                  key: '1',
                  label: '钢梁校核步骤',
                }
              ]}
            />
          </div>
        </div>

        <div className="sider-footer">
          <Menu
            mode="inline"
            selectable={false}
            items={[
              {
                key: 'explore',
                icon: <CompassOutlined />,
                label: 'Explore',
              },
              {
                key: 'settings',
                icon: <SettingOutlined />,
                label: 'Settings',
              }
            ]}
          />
        </div>
      </Sider>

      <Content className="chat-main-content">
        <div className="chat-header">
          <div className="chat-header-title">
            <Title level={5} style={{ margin: 0, fontWeight: 600 }}>OpenDesign Agent</Title>
            <StatusBar />
          </div>
        </div>
        
        <div className="chat-thread-container">
          <AssistantRuntimeSurface />
        </div>
      </Content>
    </Layout>
  );
}
