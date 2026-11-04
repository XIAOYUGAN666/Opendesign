# 官方 token 名称核对表（Spec 附件）

创建：2026-11-03。最近修订：2026-11-04。状态：已确认设计基线及三步顺序的最终整体审阅来源附件；当前不生成 plan，产品未实施。此前预览作废，其 token 映射不构成产品采用决定。见 [主 Spec](2026-11-03-ads-design-system-design.md) 和 [采用清单](2026-11-03-ads-design-system-coverage.md)。本表仅为名称／主题对账，正式全量 token 说明纳入第一步的 `apps/desktop/docs/design-system-foundations.md`，同步实现真实 token／主题等独立基础代码及可调用映射，逐项满足主 Spec 第 12.1、13.1 节；第二步基础组件代码实际消费这些基础，第三步再完成现有业务前端接入。本次未重新抓取 token 产物。

本表由已核查的官方 `@atlaskit/tokens 20.9.0` 发布产物 `dist/cjs/artifacts/themes/atlassian-{light,dark,spacing,shape,typography,motion}.js` 读取 CSS 声明名后去重，记录 623 个名称及出现的主题。它是来源快照索引，不是稳定公开 API 目录，不复制 token 值，不作为产品生成文件。用途及官网引入版本由 [官方 All tokens](https://atlassian.design/components/tokens/all-tokens) 核对；发布阶段另查 [Release phases](https://atlassian.design/release-phases) 和对应条目，许可来自所冻结官方包的 LICENSE／元数据，别名指向从该包来源核实，不能把这些信息全部归给 All tokens 页面。官方 typed token 名与本表 CSS 属性名不是同一种接口。

tarball SHA-256：`423b7f2817d6bacc9da257a818d3248ec9980d40a0b371e31ffa75329c980d0f`。Light 与 Dark 各 467 名，spacing 38、shape 11、typography 23、motion 84；不同产物存在重叠，合并为 623 名。全部条目的本轮产品实施：未进行；现有产品采用情况尚未逐项核验，不能由名称表推断成熟度。

不要手改本表的名称、主题或数量；来源版本变化时从新产物重新生成、比较新增／修改／弃用差异。名称存在不表示可以用于业务，也不代表带 feature flag 的值已普遍发布。分类“待核对映射”不构成新增依赖或产品 token 授权。

| ID   | 官方 CSS 名称                                     | 来源主题    | 采用审计                                                             |
| ---- | ------------------------------------------------- | ----------- | -------------------------------------------------------------------- |
| T001 | `--ds-UNSAFE-transparent`                         | light, dark | utility.UNSAFE.transparent：官方用途为新旧主题兼容；不按前缀判断禁用 |
| T002 | `--ds-avatar-enter`                               | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T003 | `--ds-avatar-exit`                                | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T004 | `--ds-avatar-hovered`                             | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T005 | `--ds-background-accent-blue-bolder`              | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T006 | `--ds-background-accent-blue-bolder-hovered`      | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T007 | `--ds-background-accent-blue-bolder-pressed`      | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T008 | `--ds-background-accent-blue-subtle`              | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T009 | `--ds-background-accent-blue-subtle-hovered`      | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T010 | `--ds-background-accent-blue-subtle-pressed`      | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T011 | `--ds-background-accent-blue-subtler`             | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T012 | `--ds-background-accent-blue-subtler-hovered`     | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T013 | `--ds-background-accent-blue-subtler-pressed`     | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T014 | `--ds-background-accent-blue-subtlest`            | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T015 | `--ds-background-accent-blue-subtlest-hovered`    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T016 | `--ds-background-accent-blue-subtlest-pressed`    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T017 | `--ds-background-accent-gray-bolder`              | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T018 | `--ds-background-accent-gray-bolder-hovered`      | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T019 | `--ds-background-accent-gray-bolder-pressed`      | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T020 | `--ds-background-accent-gray-subtle`              | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T021 | `--ds-background-accent-gray-subtle-hovered`      | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T022 | `--ds-background-accent-gray-subtle-pressed`      | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T023 | `--ds-background-accent-gray-subtler`             | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T024 | `--ds-background-accent-gray-subtler-hovered`     | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T025 | `--ds-background-accent-gray-subtler-pressed`     | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T026 | `--ds-background-accent-gray-subtlest`            | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T027 | `--ds-background-accent-gray-subtlest-hovered`    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T028 | `--ds-background-accent-gray-subtlest-pressed`    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T029 | `--ds-background-accent-green-bolder`             | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T030 | `--ds-background-accent-green-bolder-hovered`     | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T031 | `--ds-background-accent-green-bolder-pressed`     | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T032 | `--ds-background-accent-green-subtle`             | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T033 | `--ds-background-accent-green-subtle-hovered`     | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T034 | `--ds-background-accent-green-subtle-pressed`     | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T035 | `--ds-background-accent-green-subtler`            | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T036 | `--ds-background-accent-green-subtler-hovered`    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T037 | `--ds-background-accent-green-subtler-pressed`    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T038 | `--ds-background-accent-green-subtlest`           | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T039 | `--ds-background-accent-green-subtlest-hovered`   | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T040 | `--ds-background-accent-green-subtlest-pressed`   | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T041 | `--ds-background-accent-lime-bolder`              | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T042 | `--ds-background-accent-lime-bolder-hovered`      | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T043 | `--ds-background-accent-lime-bolder-pressed`      | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T044 | `--ds-background-accent-lime-subtle`              | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T045 | `--ds-background-accent-lime-subtle-hovered`      | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T046 | `--ds-background-accent-lime-subtle-pressed`      | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T047 | `--ds-background-accent-lime-subtler`             | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T048 | `--ds-background-accent-lime-subtler-hovered`     | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T049 | `--ds-background-accent-lime-subtler-pressed`     | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T050 | `--ds-background-accent-lime-subtlest`            | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T051 | `--ds-background-accent-lime-subtlest-hovered`    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T052 | `--ds-background-accent-lime-subtlest-pressed`    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T053 | `--ds-background-accent-magenta-bolder`           | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T054 | `--ds-background-accent-magenta-bolder-hovered`   | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T055 | `--ds-background-accent-magenta-bolder-pressed`   | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T056 | `--ds-background-accent-magenta-subtle`           | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T057 | `--ds-background-accent-magenta-subtle-hovered`   | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T058 | `--ds-background-accent-magenta-subtle-pressed`   | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T059 | `--ds-background-accent-magenta-subtler`          | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T060 | `--ds-background-accent-magenta-subtler-hovered`  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T061 | `--ds-background-accent-magenta-subtler-pressed`  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T062 | `--ds-background-accent-magenta-subtlest`         | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T063 | `--ds-background-accent-magenta-subtlest-hovered` | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T064 | `--ds-background-accent-magenta-subtlest-pressed` | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T065 | `--ds-background-accent-orange-bolder`            | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T066 | `--ds-background-accent-orange-bolder-hovered`    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T067 | `--ds-background-accent-orange-bolder-pressed`    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T068 | `--ds-background-accent-orange-subtle`            | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T069 | `--ds-background-accent-orange-subtle-hovered`    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T070 | `--ds-background-accent-orange-subtle-pressed`    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T071 | `--ds-background-accent-orange-subtler`           | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T072 | `--ds-background-accent-orange-subtler-hovered`   | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T073 | `--ds-background-accent-orange-subtler-pressed`   | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T074 | `--ds-background-accent-orange-subtlest`          | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T075 | `--ds-background-accent-orange-subtlest-hovered`  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T076 | `--ds-background-accent-orange-subtlest-pressed`  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T077 | `--ds-background-accent-purple-bolder`            | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T078 | `--ds-background-accent-purple-bolder-hovered`    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T079 | `--ds-background-accent-purple-bolder-pressed`    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T080 | `--ds-background-accent-purple-subtle`            | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T081 | `--ds-background-accent-purple-subtle-hovered`    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T082 | `--ds-background-accent-purple-subtle-pressed`    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T083 | `--ds-background-accent-purple-subtler`           | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T084 | `--ds-background-accent-purple-subtler-hovered`   | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T085 | `--ds-background-accent-purple-subtler-pressed`   | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T086 | `--ds-background-accent-purple-subtlest`          | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T087 | `--ds-background-accent-purple-subtlest-hovered`  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T088 | `--ds-background-accent-purple-subtlest-pressed`  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T089 | `--ds-background-accent-red-bolder`               | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T090 | `--ds-background-accent-red-bolder-hovered`       | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T091 | `--ds-background-accent-red-bolder-pressed`       | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T092 | `--ds-background-accent-red-subtle`               | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T093 | `--ds-background-accent-red-subtle-hovered`       | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T094 | `--ds-background-accent-red-subtle-pressed`       | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T095 | `--ds-background-accent-red-subtler`              | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T096 | `--ds-background-accent-red-subtler-hovered`      | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T097 | `--ds-background-accent-red-subtler-pressed`      | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T098 | `--ds-background-accent-red-subtlest`             | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T099 | `--ds-background-accent-red-subtlest-hovered`     | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T100 | `--ds-background-accent-red-subtlest-pressed`     | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T101 | `--ds-background-accent-teal-bolder`              | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T102 | `--ds-background-accent-teal-bolder-hovered`      | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T103 | `--ds-background-accent-teal-bolder-pressed`      | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T104 | `--ds-background-accent-teal-subtle`              | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T105 | `--ds-background-accent-teal-subtle-hovered`      | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T106 | `--ds-background-accent-teal-subtle-pressed`      | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T107 | `--ds-background-accent-teal-subtler`             | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T108 | `--ds-background-accent-teal-subtler-hovered`     | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T109 | `--ds-background-accent-teal-subtler-pressed`     | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T110 | `--ds-background-accent-teal-subtlest`            | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T111 | `--ds-background-accent-teal-subtlest-hovered`    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T112 | `--ds-background-accent-teal-subtlest-pressed`    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T113 | `--ds-background-accent-yellow-bolder`            | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T114 | `--ds-background-accent-yellow-bolder-hovered`    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T115 | `--ds-background-accent-yellow-bolder-pressed`    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T116 | `--ds-background-accent-yellow-subtle`            | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T117 | `--ds-background-accent-yellow-subtle-hovered`    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T118 | `--ds-background-accent-yellow-subtle-pressed`    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T119 | `--ds-background-accent-yellow-subtler`           | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T120 | `--ds-background-accent-yellow-subtler-hovered`   | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T121 | `--ds-background-accent-yellow-subtler-pressed`   | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T122 | `--ds-background-accent-yellow-subtlest`          | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T123 | `--ds-background-accent-yellow-subtlest-hovered`  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T124 | `--ds-background-accent-yellow-subtlest-pressed`  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T125 | `--ds-background-brand-bold`                      | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T126 | `--ds-background-brand-bold-hovered`              | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T127 | `--ds-background-brand-bold-pressed`              | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T128 | `--ds-background-brand-boldest`                   | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T129 | `--ds-background-brand-boldest-hovered`           | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T130 | `--ds-background-brand-boldest-pressed`           | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T131 | `--ds-background-brand-subtlest`                  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T132 | `--ds-background-brand-subtlest-hovered`          | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T133 | `--ds-background-brand-subtlest-pressed`          | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T134 | `--ds-background-code-added-highlight`            | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T135 | `--ds-background-code-added-line`                 | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T136 | `--ds-background-code-default`                    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T137 | `--ds-background-code-gutter`                     | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T138 | `--ds-background-code-highlight`                  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T139 | `--ds-background-code-removed-highlight`          | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T140 | `--ds-background-code-removed-line`               | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T141 | `--ds-background-danger`                          | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T142 | `--ds-background-danger-bold`                     | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T143 | `--ds-background-danger-bold-hovered`             | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T144 | `--ds-background-danger-bold-pressed`             | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T145 | `--ds-background-danger-hovered`                  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T146 | `--ds-background-danger-pressed`                  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T147 | `--ds-background-danger-subtle`                   | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T148 | `--ds-background-danger-subtler`                  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T149 | `--ds-background-danger-subtler-hovered`          | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T150 | `--ds-background-danger-subtler-pressed`          | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T151 | `--ds-background-disabled`                        | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T152 | `--ds-background-discovery`                       | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T153 | `--ds-background-discovery-bold`                  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T154 | `--ds-background-discovery-bold-hovered`          | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T155 | `--ds-background-discovery-bold-pressed`          | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T156 | `--ds-background-discovery-hovered`               | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T157 | `--ds-background-discovery-pressed`               | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T158 | `--ds-background-discovery-subtle`                | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T159 | `--ds-background-discovery-subtler`               | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T160 | `--ds-background-discovery-subtler-hovered`       | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T161 | `--ds-background-discovery-subtler-pressed`       | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T162 | `--ds-background-information`                     | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T163 | `--ds-background-information-bold`                | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T164 | `--ds-background-information-bold-hovered`        | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T165 | `--ds-background-information-bold-pressed`        | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T166 | `--ds-background-information-hovered`             | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T167 | `--ds-background-information-pressed`             | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T168 | `--ds-background-information-subtle`              | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T169 | `--ds-background-information-subtler`             | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T170 | `--ds-background-information-subtler-hovered`     | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T171 | `--ds-background-information-subtler-pressed`     | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T172 | `--ds-background-input`                           | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T173 | `--ds-background-input-hovered`                   | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T174 | `--ds-background-input-pressed`                   | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T175 | `--ds-background-inverse-subtle`                  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T176 | `--ds-background-inverse-subtle-hovered`          | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T177 | `--ds-background-inverse-subtle-pressed`          | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T178 | `--ds-background-neutral`                         | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T179 | `--ds-background-neutral-bold`                    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T180 | `--ds-background-neutral-bold-hovered`            | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T181 | `--ds-background-neutral-bold-pressed`            | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T182 | `--ds-background-neutral-hovered`                 | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T183 | `--ds-background-neutral-pressed`                 | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T184 | `--ds-background-neutral-subtle`                  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T185 | `--ds-background-neutral-subtle-hovered`          | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T186 | `--ds-background-neutral-subtle-pressed`          | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T187 | `--ds-background-selected`                        | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T188 | `--ds-background-selected-bold`                   | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T189 | `--ds-background-selected-bold-hovered`           | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T190 | `--ds-background-selected-bold-pressed`           | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T191 | `--ds-background-selected-hovered`                | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T192 | `--ds-background-selected-pressed`                | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T193 | `--ds-background-success`                         | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T194 | `--ds-background-success-bold`                    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T195 | `--ds-background-success-bold-hovered`            | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T196 | `--ds-background-success-bold-pressed`            | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T197 | `--ds-background-success-hovered`                 | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T198 | `--ds-background-success-pressed`                 | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T199 | `--ds-background-success-subtle`                  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T200 | `--ds-background-success-subtler`                 | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T201 | `--ds-background-success-subtler-hovered`         | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T202 | `--ds-background-success-subtler-pressed`         | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T203 | `--ds-background-warning`                         | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T204 | `--ds-background-warning-bold`                    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T205 | `--ds-background-warning-bold-hovered`            | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T206 | `--ds-background-warning-bold-pressed`            | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T207 | `--ds-background-warning-hovered`                 | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T208 | `--ds-background-warning-pressed`                 | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T209 | `--ds-background-warning-subtle`                  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T210 | `--ds-background-warning-subtler`                 | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T211 | `--ds-background-warning-subtler-hovered`         | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T212 | `--ds-background-warning-subtler-pressed`         | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T213 | `--ds-blanket`                                    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T214 | `--ds-blanket-danger`                             | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T215 | `--ds-blanket-enter`                              | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T216 | `--ds-blanket-exit`                               | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T217 | `--ds-blanket-selected`                           | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T218 | `--ds-border`                                     | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T219 | `--ds-border-accent-blue`                         | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T220 | `--ds-border-accent-blue-subtle`                  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T221 | `--ds-border-accent-gray`                         | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T222 | `--ds-border-accent-gray-subtle`                  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T223 | `--ds-border-accent-green`                        | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T224 | `--ds-border-accent-green-subtle`                 | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T225 | `--ds-border-accent-lime`                         | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T226 | `--ds-border-accent-lime-subtle`                  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T227 | `--ds-border-accent-magenta`                      | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T228 | `--ds-border-accent-magenta-subtle`               | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T229 | `--ds-border-accent-orange`                       | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T230 | `--ds-border-accent-orange-subtle`                | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T231 | `--ds-border-accent-purple`                       | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T232 | `--ds-border-accent-purple-subtle`                | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T233 | `--ds-border-accent-red`                          | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T234 | `--ds-border-accent-red-subtle`                   | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T235 | `--ds-border-accent-teal`                         | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T236 | `--ds-border-accent-teal-subtle`                  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T237 | `--ds-border-accent-yellow`                       | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T238 | `--ds-border-accent-yellow-subtle`                | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T239 | `--ds-border-bold`                                | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T240 | `--ds-border-brand`                               | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T241 | `--ds-border-code`                                | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T242 | `--ds-border-danger`                              | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T243 | `--ds-border-danger-subtle`                       | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T244 | `--ds-border-disabled`                            | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T245 | `--ds-border-discovery`                           | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T246 | `--ds-border-discovery-subtle`                    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T247 | `--ds-border-focused`                             | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T248 | `--ds-border-information`                         | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T249 | `--ds-border-information-subtle`                  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T250 | `--ds-border-input`                               | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T251 | `--ds-border-input-search`                        | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T252 | `--ds-border-inverse`                             | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T253 | `--ds-border-selected`                            | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T254 | `--ds-border-success`                             | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T255 | `--ds-border-success-subtle`                      | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T256 | `--ds-border-warning`                             | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T257 | `--ds-border-warning-subtle`                      | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T258 | `--ds-border-width`                               | shape       | 待按官方用途核对映射／别名／弃用；未实施                             |
| T259 | `--ds-border-width-focused`                       | shape       | 待按官方用途核对映射／别名／弃用；未实施                             |
| T260 | `--ds-border-width-selected`                      | shape       | 待按官方用途核对映射／别名／弃用；未实施                             |
| T261 | `--ds-button-hovered`                             | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T262 | `--ds-button-pressed`                             | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T263 | `--ds-chart-blue-bold`                            | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T264 | `--ds-chart-blue-bold-hovered`                    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T265 | `--ds-chart-blue-bolder`                          | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T266 | `--ds-chart-blue-bolder-hovered`                  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T267 | `--ds-chart-blue-boldest`                         | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T268 | `--ds-chart-blue-boldest-hovered`                 | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T269 | `--ds-chart-brand`                                | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T270 | `--ds-chart-brand-hovered`                        | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T271 | `--ds-chart-categorical-1`                        | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T272 | `--ds-chart-categorical-1-hovered`                | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T273 | `--ds-chart-categorical-2`                        | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T274 | `--ds-chart-categorical-2-hovered`                | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T275 | `--ds-chart-categorical-3`                        | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T276 | `--ds-chart-categorical-3-hovered`                | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T277 | `--ds-chart-categorical-4`                        | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T278 | `--ds-chart-categorical-4-hovered`                | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T279 | `--ds-chart-categorical-5`                        | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T280 | `--ds-chart-categorical-5-hovered`                | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T281 | `--ds-chart-categorical-6`                        | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T282 | `--ds-chart-categorical-6-hovered`                | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T283 | `--ds-chart-categorical-7`                        | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T284 | `--ds-chart-categorical-7-hovered`                | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T285 | `--ds-chart-categorical-8`                        | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T286 | `--ds-chart-categorical-8-hovered`                | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T287 | `--ds-chart-danger`                               | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T288 | `--ds-chart-danger-bold`                          | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T289 | `--ds-chart-danger-bold-hovered`                  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T290 | `--ds-chart-danger-hovered`                       | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T291 | `--ds-chart-discovery`                            | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T292 | `--ds-chart-discovery-bold`                       | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T293 | `--ds-chart-discovery-bold-hovered`               | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T294 | `--ds-chart-discovery-hovered`                    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T295 | `--ds-chart-gray-bold`                            | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T296 | `--ds-chart-gray-bold-hovered`                    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T297 | `--ds-chart-gray-bolder`                          | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T298 | `--ds-chart-gray-bolder-hovered`                  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T299 | `--ds-chart-gray-boldest`                         | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T300 | `--ds-chart-gray-boldest-hovered`                 | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T301 | `--ds-chart-green-bold`                           | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T302 | `--ds-chart-green-bold-hovered`                   | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T303 | `--ds-chart-green-bolder`                         | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T304 | `--ds-chart-green-bolder-hovered`                 | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T305 | `--ds-chart-green-boldest`                        | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T306 | `--ds-chart-green-boldest-hovered`                | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T307 | `--ds-chart-information`                          | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T308 | `--ds-chart-information-bold`                     | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T309 | `--ds-chart-information-bold-hovered`             | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T310 | `--ds-chart-information-hovered`                  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T311 | `--ds-chart-lime-bold`                            | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T312 | `--ds-chart-lime-bold-hovered`                    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T313 | `--ds-chart-lime-bolder`                          | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T314 | `--ds-chart-lime-bolder-hovered`                  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T315 | `--ds-chart-lime-boldest`                         | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T316 | `--ds-chart-lime-boldest-hovered`                 | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T317 | `--ds-chart-magenta-bold`                         | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T318 | `--ds-chart-magenta-bold-hovered`                 | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T319 | `--ds-chart-magenta-bolder`                       | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T320 | `--ds-chart-magenta-bolder-hovered`               | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T321 | `--ds-chart-magenta-boldest`                      | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T322 | `--ds-chart-magenta-boldest-hovered`              | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T323 | `--ds-chart-neutral`                              | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T324 | `--ds-chart-neutral-hovered`                      | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T325 | `--ds-chart-orange-bold`                          | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T326 | `--ds-chart-orange-bold-hovered`                  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T327 | `--ds-chart-orange-bolder`                        | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T328 | `--ds-chart-orange-bolder-hovered`                | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T329 | `--ds-chart-orange-boldest`                       | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T330 | `--ds-chart-orange-boldest-hovered`               | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T331 | `--ds-chart-purple-bold`                          | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T332 | `--ds-chart-purple-bold-hovered`                  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T333 | `--ds-chart-purple-bolder`                        | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T334 | `--ds-chart-purple-bolder-hovered`                | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T335 | `--ds-chart-purple-boldest`                       | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T336 | `--ds-chart-purple-boldest-hovered`               | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T337 | `--ds-chart-red-bold`                             | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T338 | `--ds-chart-red-bold-hovered`                     | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T339 | `--ds-chart-red-bolder`                           | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T340 | `--ds-chart-red-bolder-hovered`                   | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T341 | `--ds-chart-red-boldest`                          | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T342 | `--ds-chart-red-boldest-hovered`                  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T343 | `--ds-chart-success`                              | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T344 | `--ds-chart-success-bold`                         | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T345 | `--ds-chart-success-bold-hovered`                 | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T346 | `--ds-chart-success-hovered`                      | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T347 | `--ds-chart-teal-bold`                            | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T348 | `--ds-chart-teal-bold-hovered`                    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T349 | `--ds-chart-teal-bolder`                          | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T350 | `--ds-chart-teal-bolder-hovered`                  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T351 | `--ds-chart-teal-boldest`                         | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T352 | `--ds-chart-teal-boldest-hovered`                 | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T353 | `--ds-chart-warning`                              | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T354 | `--ds-chart-warning-bold`                         | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T355 | `--ds-chart-warning-bold-hovered`                 | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T356 | `--ds-chart-warning-hovered`                      | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T357 | `--ds-chart-yellow-bold`                          | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T358 | `--ds-chart-yellow-bold-hovered`                  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T359 | `--ds-chart-yellow-bolder`                        | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T360 | `--ds-chart-yellow-bolder-hovered`                | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T361 | `--ds-chart-yellow-boldest`                       | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T362 | `--ds-chart-yellow-boldest-hovered`               | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T363 | `--ds-duration-instant`                           | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T364 | `--ds-duration-long`                              | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T365 | `--ds-duration-medium`                            | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T366 | `--ds-duration-short`                             | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T367 | `--ds-duration-xlong`                             | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T368 | `--ds-duration-xshort`                            | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T369 | `--ds-duration-xxlong`                            | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T370 | `--ds-duration-xxshort`                           | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T371 | `--ds-easing-in-practical`                        | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T372 | `--ds-easing-inout-bold`                          | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T373 | `--ds-easing-out-bold`                            | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T374 | `--ds-easing-out-practical`                       | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T375 | `--ds-easing-spring`                              | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T376 | `--ds-elevation-surface-current`                  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T377 | `--ds-flag-enter`                                 | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T378 | `--ds-flag-exit`                                  | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T379 | `--ds-flag-reposition`                            | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T380 | `--ds-font-body`                                  | typography  | 待按官方用途核对映射／别名／弃用；未实施                             |
| T381 | `--ds-font-body-large`                            | typography  | 待按官方用途核对映射／别名／弃用；未实施                             |
| T382 | `--ds-font-body-small`                            | typography  | 待按官方用途核对映射／别名／弃用；未实施                             |
| T383 | `--ds-font-code`                                  | typography  | 待按官方用途核对映射／别名／弃用；未实施                             |
| T384 | `--ds-font-family-body`                           | typography  | 待按官方用途核对映射／别名／弃用；未实施                             |
| T385 | `--ds-font-family-brand-body`                     | typography  | Charlie 品牌字体：本次 UI 不采用                                     |
| T386 | `--ds-font-family-brand-heading`                  | typography  | Charlie 品牌字体：本次 UI 不采用                                     |
| T387 | `--ds-font-family-code`                           | typography  | 待按官方用途核对映射／别名／弃用；未实施                             |
| T388 | `--ds-font-family-heading`                        | typography  | 待按官方用途核对映射／别名／弃用；未实施                             |
| T389 | `--ds-font-heading-large`                         | typography  | 待按官方用途核对映射／别名／弃用；未实施                             |
| T390 | `--ds-font-heading-medium`                        | typography  | 待按官方用途核对映射／别名／弃用；未实施                             |
| T391 | `--ds-font-heading-small`                         | typography  | 待按官方用途核对映射／别名／弃用；未实施                             |
| T392 | `--ds-font-heading-xlarge`                        | typography  | 待按官方用途核对映射／别名／弃用；未实施                             |
| T393 | `--ds-font-heading-xsmall`                        | typography  | 待按官方用途核对映射／别名／弃用；未实施                             |
| T394 | `--ds-font-heading-xxlarge`                       | typography  | 待按官方用途核对映射／别名／弃用；未实施                             |
| T395 | `--ds-font-heading-xxsmall`                       | typography  | 待按官方用途核对映射／别名／弃用；未实施                             |
| T396 | `--ds-font-metric-large`                          | typography  | 待按官方用途核对映射／别名／弃用；未实施                             |
| T397 | `--ds-font-metric-medium`                         | typography  | 待按官方用途核对映射／别名／弃用；未实施                             |
| T398 | `--ds-font-metric-small`                          | typography  | 待按官方用途核对映射／别名／弃用；未实施                             |
| T399 | `--ds-font-weight-bold`                           | typography  | 待按官方用途核对映射／别名／弃用；未实施                             |
| T400 | `--ds-font-weight-medium`                         | typography  | 待按官方用途核对映射／别名／弃用；未实施                             |
| T401 | `--ds-font-weight-regular`                        | typography  | 待按官方用途核对映射／别名／弃用；未实施                             |
| T402 | `--ds-font-weight-semibold`                       | typography  | 待按官方用途核对映射／别名／弃用；未实施                             |
| T403 | `--ds-form-message-enter`                         | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T404 | `--ds-form-message-exit`                          | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T405 | `--ds-icon`                                       | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T406 | `--ds-icon-accent-blue`                           | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T407 | `--ds-icon-accent-gray`                           | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T408 | `--ds-icon-accent-green`                          | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T409 | `--ds-icon-accent-lime`                           | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T410 | `--ds-icon-accent-magenta`                        | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T411 | `--ds-icon-accent-orange`                         | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T412 | `--ds-icon-accent-purple`                         | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T413 | `--ds-icon-accent-red`                            | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T414 | `--ds-icon-accent-teal`                           | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T415 | `--ds-icon-accent-yellow`                         | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T416 | `--ds-icon-brand`                                 | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T417 | `--ds-icon-danger`                                | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T418 | `--ds-icon-disabled`                              | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T419 | `--ds-icon-discovery`                             | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T420 | `--ds-icon-information`                           | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T421 | `--ds-icon-inverse`                               | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T422 | `--ds-icon-selected`                              | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T423 | `--ds-icon-subtle`                                | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T424 | `--ds-icon-subtlest`                              | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T425 | `--ds-icon-success`                               | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T426 | `--ds-icon-warning`                               | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T427 | `--ds-icon-warning-inverse`                       | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T428 | `--ds-iconography-enter-cycle-up`                 | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T429 | `--ds-iconography-enter-fade`                     | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T430 | `--ds-iconography-exit-cycle-up`                  | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T431 | `--ds-iconography-exit-fade`                      | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T432 | `--ds-input`                                      | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T433 | `--ds-input-selection`                            | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T434 | `--ds-input-toggle`                               | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T435 | `--ds-interaction-hovered`                        | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T436 | `--ds-interaction-pressed`                        | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T437 | `--ds-keyframe-fade-in`                           | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T438 | `--ds-keyframe-fade-out`                          | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T439 | `--ds-keyframe-grid-column-in`                    | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T440 | `--ds-keyframe-grid-column-out`                   | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T441 | `--ds-keyframe-scale-in-medium`                   | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T442 | `--ds-keyframe-scale-in-small`                    | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T443 | `--ds-keyframe-scale-out-medium`                  | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T444 | `--ds-keyframe-scale-out-small`                   | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T445 | `--ds-keyframe-slide-in-bottom-short`             | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T446 | `--ds-keyframe-slide-in-left-half`                | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T447 | `--ds-keyframe-slide-in-left-short`               | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T448 | `--ds-keyframe-slide-in-right-short`              | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T449 | `--ds-keyframe-slide-in-top-short`                | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T450 | `--ds-keyframe-slide-out-bottom-short`            | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T451 | `--ds-keyframe-slide-out-left-half`               | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T452 | `--ds-keyframe-slide-out-left-short`              | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T453 | `--ds-keyframe-slide-out-right-short`             | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T454 | `--ds-keyframe-slide-out-top-short`               | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T455 | `--ds-label-enter`                                | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T456 | `--ds-label-exit`                                 | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T457 | `--ds-link`                                       | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T458 | `--ds-link-pressed`                               | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T459 | `--ds-link-visited`                               | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T460 | `--ds-link-visited-pressed`                       | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T461 | `--ds-listitem-hovered`                           | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T462 | `--ds-listitem-pressed`                           | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T463 | `--ds-listitem-selected`                          | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T464 | `--ds-modal-enter`                                | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T465 | `--ds-modal-exit`                                 | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T466 | `--ds-opacity-disabled`                           | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T467 | `--ds-opacity-loading`                            | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T468 | `--ds-panel-content-enter`                        | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T469 | `--ds-panel-content-exit`                         | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T470 | `--ds-panel-enter`                                | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T471 | `--ds-panel-enter-left`                           | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T472 | `--ds-panel-enter-right`                          | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T473 | `--ds-panel-exit`                                 | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T474 | `--ds-panel-exit-left`                            | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T475 | `--ds-panel-exit-right`                           | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T476 | `--ds-popup-enter-bottom`                         | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T477 | `--ds-popup-enter-left`                           | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T478 | `--ds-popup-enter-right`                          | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T479 | `--ds-popup-enter-top`                            | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T480 | `--ds-popup-exit-bottom`                          | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T481 | `--ds-popup-exit-left`                            | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T482 | `--ds-popup-exit-right`                           | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T483 | `--ds-popup-exit-top`                             | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T484 | `--ds-radius-full`                                | shape       | 待按官方用途核对映射／别名／弃用；未实施                             |
| T485 | `--ds-radius-large`                               | shape       | 待按官方用途核对映射／别名／弃用；未实施                             |
| T486 | `--ds-radius-medium`                              | shape       | 待按官方用途核对映射／别名／弃用；未实施                             |
| T487 | `--ds-radius-small`                               | shape       | 待按官方用途核对映射／别名／弃用；未实施                             |
| T488 | `--ds-radius-tile`                                | shape       | 待按官方用途核对映射／别名／弃用；未实施                             |
| T489 | `--ds-radius-xlarge`                              | shape       | 待按官方用途核对映射／别名／弃用；未实施                             |
| T490 | `--ds-radius-xsmall`                              | shape       | 待按官方用途核对映射／别名／弃用；未实施                             |
| T491 | `--ds-radius-xxlarge`                             | shape       | 待按官方用途核对映射／别名／弃用；未实施                             |
| T492 | `--ds-rovo-background-brand-bold`                 | light, dark | Rovo 专属：默认不采用，保留品牌边界                                  |
| T493 | `--ds-rovo-background-brand-bold-hovered`         | light, dark | Rovo 专属：默认不采用，保留品牌边界                                  |
| T494 | `--ds-rovo-background-brand-bold-pressed`         | light, dark | Rovo 专属：默认不采用，保留品牌边界                                  |
| T495 | `--ds-rovo-border-blue`                           | light, dark | Rovo 专属：默认不采用，保留品牌边界                                  |
| T496 | `--ds-rovo-border-lime`                           | light, dark | Rovo 专属：默认不采用，保留品牌边界                                  |
| T497 | `--ds-rovo-border-purple`                         | light, dark | Rovo 专属：默认不采用，保留品牌边界                                  |
| T498 | `--ds-rovo-border-saffron`                        | light, dark | Rovo 专属：默认不采用，保留品牌边界                                  |
| T499 | `--ds-rovo-icon-blue`                             | light, dark | Rovo 专属：默认不采用，保留品牌边界                                  |
| T500 | `--ds-rovo-icon-lime`                             | light, dark | Rovo 专属：默认不采用，保留品牌边界                                  |
| T501 | `--ds-rovo-icon-purple`                           | light, dark | Rovo 专属：默认不采用，保留品牌边界                                  |
| T502 | `--ds-rovo-icon-saffron`                          | light, dark | Rovo 专属：默认不采用，保留品牌边界                                  |
| T503 | `--ds-rovo-surface-overlay`                       | light, dark | Rovo 专属：默认不采用，保留品牌边界                                  |
| T504 | `--ds-rovo-surface-overlay-hovered`               | light, dark | Rovo 专属：默认不采用，保留品牌边界                                  |
| T505 | `--ds-rovo-surface-overlay-pressed`               | light, dark | Rovo 专属：默认不采用，保留品牌边界                                  |
| T506 | `--ds-shadow-overflow`                            | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T507 | `--ds-shadow-overflow-perimeter`                  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T508 | `--ds-shadow-overflow-spread`                     | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T509 | `--ds-shadow-overlay`                             | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T510 | `--ds-shadow-raised`                              | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T511 | `--ds-sidenav-enter-left`                         | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T512 | `--ds-sidenav-enter-right`                        | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T513 | `--ds-sidenav-exit-left`                          | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T514 | `--ds-sidenav-exit-right`                         | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T515 | `--ds-skeleton`                                   | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T516 | `--ds-skeleton-subtle`                            | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T517 | `--ds-space-0`                                    | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T518 | `--ds-space-025`                                  | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T519 | `--ds-space-050`                                  | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T520 | `--ds-space-075`                                  | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T521 | `--ds-space-100`                                  | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T522 | `--ds-space-1000`                                 | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T523 | `--ds-space-150`                                  | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T524 | `--ds-space-200`                                  | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T525 | `--ds-space-250`                                  | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T526 | `--ds-space-300`                                  | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T527 | `--ds-space-400`                                  | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T528 | `--ds-space-500`                                  | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T529 | `--ds-space-600`                                  | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T530 | `--ds-space-800`                                  | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T531 | `--ds-space-gap-large`                            | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T532 | `--ds-space-gap-medium`                           | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T533 | `--ds-space-gap-small`                            | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T534 | `--ds-space-gap-xlarge`                           | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T535 | `--ds-space-gap-xsmall`                           | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T536 | `--ds-space-gap-xxlarge`                          | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T537 | `--ds-space-gap-xxsmall`                          | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T538 | `--ds-space-inset-3xlarge`                        | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T539 | `--ds-space-inset-large`                          | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T540 | `--ds-space-inset-medium`                         | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T541 | `--ds-space-inset-small`                          | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T542 | `--ds-space-inset-xlarge`                         | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T543 | `--ds-space-inset-xsmall`                         | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T544 | `--ds-space-inset-xxlarge`                        | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T545 | `--ds-space-inset-xxsmall`                        | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T546 | `--ds-space-negative-025`                         | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T547 | `--ds-space-negative-050`                         | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T548 | `--ds-space-negative-075`                         | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T549 | `--ds-space-negative-100`                         | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T550 | `--ds-space-negative-150`                         | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T551 | `--ds-space-negative-200`                         | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T552 | `--ds-space-negative-250`                         | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T553 | `--ds-space-negative-300`                         | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T554 | `--ds-space-negative-400`                         | spacing     | 待按官方用途核对映射／别名／弃用；未实施                             |
| T555 | `--ds-spotlight-enter`                            | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T556 | `--ds-spotlight-exit`                             | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T557 | `--ds-surface`                                    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T558 | `--ds-surface-container`                          | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T559 | `--ds-surface-container-hovered`                  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T560 | `--ds-surface-container-pressed`                  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T561 | `--ds-surface-hovered`                            | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T562 | `--ds-surface-overlay`                            | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T563 | `--ds-surface-overlay-hovered`                    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T564 | `--ds-surface-overlay-pressed`                    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T565 | `--ds-surface-pressed`                            | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T566 | `--ds-surface-raised`                             | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T567 | `--ds-surface-raised-hovered`                     | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T568 | `--ds-surface-raised-pressed`                     | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T569 | `--ds-surface-sunken`                             | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T570 | `--ds-tab`                                        | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T571 | `--ds-tab-indicator-enter-left`                   | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T572 | `--ds-tab-indicator-enter-right`                  | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T573 | `--ds-tab-indicator-exit-left`                    | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T574 | `--ds-tab-indicator-exit-right`                   | motion      | 动效来源：实验阶段／用途复核后映射                                   |
| T575 | `--ds-text`                                       | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T576 | `--ds-text-accent-blue`                           | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T577 | `--ds-text-accent-blue-bolder`                    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T578 | `--ds-text-accent-gray`                           | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T579 | `--ds-text-accent-gray-bolder`                    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T580 | `--ds-text-accent-green`                          | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T581 | `--ds-text-accent-green-bolder`                   | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T582 | `--ds-text-accent-lime`                           | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T583 | `--ds-text-accent-lime-bolder`                    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T584 | `--ds-text-accent-magenta`                        | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T585 | `--ds-text-accent-magenta-bolder`                 | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T586 | `--ds-text-accent-orange`                         | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T587 | `--ds-text-accent-orange-bolder`                  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T588 | `--ds-text-accent-purple`                         | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T589 | `--ds-text-accent-purple-bolder`                  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T590 | `--ds-text-accent-red`                            | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T591 | `--ds-text-accent-red-bolder`                     | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T592 | `--ds-text-accent-teal`                           | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T593 | `--ds-text-accent-teal-bolder`                    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T594 | `--ds-text-accent-yellow`                         | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T595 | `--ds-text-accent-yellow-bolder`                  | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T596 | `--ds-text-brand`                                 | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T597 | `--ds-text-code-accent-1`                         | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T598 | `--ds-text-code-accent-2`                         | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T599 | `--ds-text-code-comments`                         | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T600 | `--ds-text-code-default`                          | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T601 | `--ds-text-code-functions`                        | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T602 | `--ds-text-code-gutter`                           | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T603 | `--ds-text-code-keywords`                         | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T604 | `--ds-text-code-numbers`                          | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T605 | `--ds-text-code-operators`                        | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T606 | `--ds-text-code-strings`                          | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T607 | `--ds-text-code-tags`                             | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T608 | `--ds-text-danger`                                | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T609 | `--ds-text-danger-bolder`                         | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T610 | `--ds-text-disabled`                              | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T611 | `--ds-text-discovery`                             | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T612 | `--ds-text-discovery-bolder`                      | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T613 | `--ds-text-information`                           | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T614 | `--ds-text-information-bolder`                    | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T615 | `--ds-text-inverse`                               | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T616 | `--ds-text-selected`                              | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T617 | `--ds-text-subtle`                                | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T618 | `--ds-text-subtlest`                              | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T619 | `--ds-text-success`                               | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T620 | `--ds-text-success-bolder`                        | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T621 | `--ds-text-warning`                               | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T622 | `--ds-text-warning-bolder`                        | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
| T623 | `--ds-text-warning-inverse`                       | light, dark | 待按官方用途核对映射／别名／弃用；未实施                             |
