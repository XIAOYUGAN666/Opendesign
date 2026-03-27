import { Alert } from 'antd';

export function Disclaimer() {
  return (
    <Alert
      type="warning"
      showIcon
      message="免责声明"
      description="本系统输出的所有结果仅供工程设计阶段参考，不可以此作为正式设计依据。"
    />
  );
}
