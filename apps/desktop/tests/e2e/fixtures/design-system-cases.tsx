import React, { useState } from "react";
import { createRoot } from "react-dom/client";
import { MoreHorizontal } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ApprovalCard } from "@/components/assistant-ui/elements/approval-card";
import { Toggle } from "@/components/ui/toggle";
import { Label } from "@/components/ui/label";
import { Progress, ProgressLabel } from "@/components/ui/progress";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardHeader,
  CardTitle,
  CardAction,
  CardContent,
} from "@/components/ui/card";
import {
  Dialog,
  DialogTrigger,
  DialogContent,
  DialogTitle,
  DialogDescription,
} from "@/components/ui/dialog";
import {
  Select,
  SelectTrigger,
  SelectValue,
  SelectContent,
  SelectItem,
} from "@/components/ui/select";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import { DataTable, type SortingState } from "@/components/ui/data-table";
import {
  Alert,
  AlertDescription,
  AlertTitle,
  InlineMessage,
} from "@/components/ui/alert";
import { Toaster, createToastManager } from "@/components/ui/toast";
import { Skeleton } from "@/components/ui/skeleton";
import {
  ThreadLoadSkeleton,
  ThreadLoadView,
} from "@/features/chat/components/thread-load-view";
import {
  Combobox,
  ComboboxInput,
  ComboboxContent,
  ComboboxEmpty,
  ComboboxList,
} from "@/components/ui/combobox";
import { Calendar } from "@/components/ui/calendar";
import {
  Spotlight,
  SpotlightTrigger,
  SpotlightContent,
  SpotlightTitle,
  SpotlightClose,
} from "@/components/ui/spotlight";
import {
  Breadcrumb,
  BreadcrumbList,
  BreadcrumbItem,
  BreadcrumbLink,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from "@/components/ui/breadcrumb";
import {
  Table,
  TableBody,
  TableCaption,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

function SelectCase() {
  return (
    <Select
      defaultValue="one"
      items={[
        { value: "one", label: "第一分类" },
        { value: "two", label: "第二分类" },
      ]}
    >
      <SelectTrigger aria-label="分类">
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        <SelectItem value="one">第一分类</SelectItem>
        <SelectItem value="two">第二分类</SelectItem>
      </SelectContent>
    </Select>
  );
}
function Cases({ id }: { id: string }) {
  const [sorting, setSorting] = useState<SortingState>([]);
  const [manager] = useState(() => createToastManager());
  if (id === "page-loading" || id === "transcript-loading")
    return (
      <div className="h-full w-full min-w-0">
        {id === "page-loading" ? (
          <ThreadLoadView />
        ) : (
          <ThreadLoadSkeleton readOnly />
        )}
      </div>
    );
  if (id === "approval-receipts")
    return (
      <>
        <ApprovalCard
          state="done"
          title="完成操作"
          subtitle="权威完成回执"
          statusLabel="已完成"
        />
        <ApprovalCard
          state="denied"
          title="拒绝操作"
          subtitle="权威拒绝回执"
          statusLabel="已拒绝"
        />
      </>
    );
  if (id === "typography")
    return (
      <>
        <Button>字体按钮</Button>
        <Toggle>字体切换</Toggle>
        <Label>字体标签</Label>
        <Input aria-label="字体输入" />
        <Progress value={50}>
          <ProgressLabel>字体进度</ProgressLabel>
        </Progress>
        <Card>
          <CardHeader>
            <CardTitle className="text-body-small font-medium">
              字体卡片
            </CardTitle>
          </CardHeader>
        </Card>
        <DataTable
          columns={[{ accessorKey: "name", header: "排序列" }]}
          data={[{ id: "a", name: "甲" }]}
          getRowId={(row) => row.id}
          sorting={sorting}
          onSortingChange={setSorting}
        />
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>普通表头</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            <TableRow>
              <TableCell>正文单元格</TableCell>
            </TableRow>
          </TableBody>
        </Table>
        <p className="text-body">普通正文</p>
        <p className="text-body-small">小号正文</p>
        <p className="text-body font-semibold">正文半粗</p>
        <p className="text-body-small font-semibold">小号正文半粗</p>
        <p className="text-heading-small">标题正文</p>
      </>
    );
  if (id === "bold")
    return (
      <Toaster toastManager={manager}>
        {(["success", "error", "info", "warning"] as const).flatMap((type) =>
          [false, true].map((persistent) => (
            <Button
              key={`${type}-${persistent}`}
              onClick={() => {
                const options = {
                  title: `通知 ${type}`,
                  description: "详情说明",
                  type,
                  actionProps: { children: "主要动作" },
                  data: {
                    appearance: type,
                    actions: [{ children: "次要动作" }],
                  },
                };
                if (persistent) manager.addToGroup(options);
                else manager.add(options);
              }}
            >
              {`${type} ${persistent ? "group" : "auto-dismiss"}`}
            </Button>
          )),
        )}
      </Toaster>
    );
  if (id === "form-extra")
    return (
      <>
        <Combobox items={[]}>
          <ComboboxInput aria-label="搜索材料" />
          <ComboboxContent>
            <ComboboxEmpty>没有结果</ComboboxEmpty>
            <ComboboxList />
          </ComboboxContent>
        </Combobox>
        <Calendar month={new Date(2026, 10, 1)} showWeekNumber />
        <Spotlight>
          <SpotlightTrigger render={<Button />}>打开提示</SpotlightTrigger>
          <SpotlightContent>
            <SpotlightTitle>实际提示</SpotlightTitle>
            <SpotlightClose>关闭提示</SpotlightClose>
          </SpotlightContent>
        </Spotlight>
      </>
    );
  if (id === "actions")
    return (
      <>
        <Button>保存</Button>
        <Button variant="outline">取消</Button>
        <Button variant="danger">删除</Button>
        <Button aria-pressed>已选中</Button>
        <Checkbox aria-label="已选择" defaultChecked />
        <Checkbox aria-label="部分选择" indeterminate />
        <Input aria-label="项目名称" placeholder="长中文名称输入" />
        <Input aria-label="错误字段" aria-invalid defaultValue="需要修正" />
      </>
    );
  if (id === "content")
    return (
      <>
        <Breadcrumb aria-label="项目路径">
          <BreadcrumbList>
            <BreadcrumbItem>
              <BreadcrumbLink href="#project">项目</BreadcrumbLink>
            </BreadcrumbItem>
            <BreadcrumbSeparator />
            <BreadcrumbItem>
              <BreadcrumbPage>当前知识库</BreadcrumbPage>
            </BreadcrumbItem>
          </BreadcrumbList>
        </Breadcrumb>
        <Skeleton style={{ width: 100, height: 16 }} />
        <Card>
          <CardHeader>
            <CardTitle>
              这个较长的中文知识库名称用于检验标题换行后仍然可以找到更多操作按钮
            </CardTitle>
            <CardAction>
              <Button variant="ghost" size="icon" aria-label="更多操作">
                <MoreHorizontal />
              </Button>
            </CardAction>
          </CardHeader>
          <CardContent>
            <Badge variant="count">12</Badge>
            <Badge variant="status" tone="success">
              已就绪
            </Badge>
            <Badge variant="tag">工程设计</Badge>
          </CardContent>
        </Card>
      </>
    );
  if (id === "overlays")
    return (
      <Toaster toastManager={manager}>
        <Dialog>
          <DialogTrigger render={<Button />}>打开弹窗</DialogTrigger>
          <DialogContent>
            <DialogTitle>实际组件弹窗</DialogTitle>
            <DialogDescription>验证焦点、主题及嵌套选择器。</DialogDescription>
            <SelectCase />
            <Button
              onClick={() =>
                manager.add({
                  title: "弹窗内通知",
                  type: "error",
                  data: { appearance: "normal" },
                })
              }
            >
              弹窗内发送通知
            </Button>
          </DialogContent>
        </Dialog>
        <Tabs defaultValue="one">
          <TabsList>
            <TabsTrigger value="one">知识库</TabsTrigger>
            <TabsTrigger value="two">插件</TabsTrigger>
          </TabsList>
          <TabsContent value="one">知识库内容</TabsContent>
          <TabsContent value="two">插件内容</TabsContent>
        </Tabs>
      </Toaster>
    );
  if (id === "data")
    return (
      <>
        <DataTable
          columns={[{ accessorKey: "name", header: "名称" }]}
          data={[
            { id: "b", name: "乙" },
            { id: "a", name: "甲" },
          ]}
          getRowId={(row) => row.id}
          sorting={sorting}
          onSortingChange={setSorting}
          caption="实际受控数据表"
        />
        <Table>
          <TableCaption>基础表格</TableCaption>
          <TableHeader>
            <TableRow>
              <TableHead scope="col">材料</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            <TableRow>
              <TableCell>木材</TableCell>
            </TableRow>
          </TableBody>
        </Table>
      </>
    );
  if (id === "feedback")
    return (
      <Toaster toastManager={manager}>
        <Alert variant="error" presentation="banner">
          <AlertTitle>连接失败</AlertTitle>
          <AlertDescription>请检查连接后重试。</AlertDescription>
        </Alert>
        <Button
          onClick={() =>
            manager.add({
              title: "保存成功",
              type: "success",
              timeout: 0,
            })
          }
        >
          显示成功
        </Button>
        <Button
          onClick={() =>
            manager.add({ title: "操作失败，请检查当前连接", type: "error" })
          }
        >
          显示错误
        </Button>
        <Button
          onClick={() =>
            manager.add({
              title: "重要错误",
              description: "请检查设置后重试。",
              type: "error",
              timeout: 0,
            })
          }
        >
          显示重要通知
        </Button>
        <Button
          onClick={() => {
            manager.addToGroup({ title: "较早消息" });
            manager.addToGroup({ title: "中间消息" });
            manager.addToGroup({ title: "最新消息" });
          }}
        >
          显示通知组
        </Button>
        <Button
          onClick={() => {
            for (let index = 0; index < 18; index++) {
              manager.add({
                title: `更新启用状态成功 ${index + 1}`,
                type: "success",
                timeout: 0,
              });
            }
          }}
        >
          连续显示十八条通知
        </Button>
        {["success", "info", "warning", "error", "loading"].map((type) => (
          <Button
            key={type}
            onClick={() =>
              manager.add({
                title: `状态 ${type}`,
                description:
                  "这是一条需要换行阅读的操作说明，用于验证图标与首行标题、说明、操作按钮的对齐。",
                type,
                timeout: 0,
                data: {
                  appearance: "normal",
                  actions: [{ children: "查看详情" }],
                },
              })
            }
          >
            {`普通 ${type}`}
          </Button>
        ))}
        <InlineMessage title="查看原因">
          保留实际失败原因与恢复入口。
        </InlineMessage>
      </Toaster>
    );
  throw new Error(`Unknown real component case: ${id}`);
}

/** Test-only mount of production exports; the running application supplies its CSS. */
export function mountCase(container: HTMLElement, caseId: string): () => void {
  const root = createRoot(container);
  root.render(<Cases id={caseId} />);
  return () => root.unmount();
}
