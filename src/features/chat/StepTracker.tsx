import { Card, Steps, Typography } from 'antd';

interface StepTrackerProps {
  steps: string[];
}

const { Paragraph } = Typography;

export function StepTracker({ steps }: StepTrackerProps) {
  if (steps.length === 0) {
    return (
      <Card title="执行步骤">
        <Paragraph type="secondary" style={{ marginBottom: 0 }}>
          暂无步骤日志，任务开始后将实时显示 Agent 执行过程。
        </Paragraph>
      </Card>
    );
  }

  return (
    <Card title="执行步骤">
      <Steps
        direction="vertical"
        current={Math.max(steps.length - 1, 0)}
        items={steps.map((step, index) => ({
          title: `步骤 ${index + 1}`,
          description: step,
        }))}
      />
    </Card>
  );
}
