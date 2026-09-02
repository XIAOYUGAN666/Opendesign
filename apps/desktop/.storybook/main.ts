import type { StorybookConfig } from "@storybook/nextjs";

const config: StorybookConfig = {
  framework: {
    name: "@storybook/nextjs",
    options: {
      nextConfigPath: "../next.config.mjs",
    },
  },
  stories: ["../src/**/*.stories.@(ts|tsx)"],
  addons: [],
};

export default config;
