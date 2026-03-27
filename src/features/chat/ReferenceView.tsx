import { Card, Descriptions, Typography } from 'antd';

interface ReferenceViewProps {
  content: string;
  referenceCode?: string;
  clauseNumber?: string;
  confidenceScore?: number;
}

const { Paragraph, Text } = Typography;

export function ReferenceView({
  content,
  referenceCode,
  clauseNumber,
  confidenceScore,
}: ReferenceViewProps) {
  if (!referenceCode && !clauseNumber) {
    return <Paragraph style={{ marginBottom: 0, marginTop: 8 }}>{content}</Paragraph>;
  }

  return (
    <Card size="small" style={{ marginTop: 8 }}>
      <Paragraph style={{ marginBottom: 12 }}>{content}</Paragraph>
      <Descriptions size="small" column={1}>
        <Descriptions.Item label="规范来源">
          <Text strong>{referenceCode ?? 'GB50005'}</Text>
        </Descriptions.Item>
        <Descriptions.Item label="条文编号">{clauseNumber ?? '未标注'}</Descriptions.Item>
        <Descriptions.Item label="置信度">
          {typeof confidenceScore === 'number' ? confidenceScore.toFixed(2) : 'N/A'}
        </Descriptions.Item>
      </Descriptions>
    </Card>
  );
}
