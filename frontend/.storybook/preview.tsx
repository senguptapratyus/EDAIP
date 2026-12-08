import "@fontsource-variable/ibm-plex-sans/wght.css";
import "@fontsource/ibm-plex-mono/400.css";
import "@fontsource/ibm-plex-mono/500.css";
import "../src/app/globals.css";

import { withThemeByClassName } from "@storybook/addon-themes";
import type { Preview } from "@storybook/nextjs-vite";
import { MotionConfig } from "motion/react";

import { Toaster } from "../src/components/ui/sonner";
import { TooltipProvider } from "../src/components/ui/tooltip";

const preview: Preview = {
  parameters: {
    layout: "padded",
    controls: { expanded: true },
    backgrounds: { disable: true },
    // Fail the a11y panel (and the test runner) on violations instead of only listing them.
    a11y: { test: "error" },
    nextjs: { appDirectory: true },
  },
  decorators: [
    (Story) => (
      <MotionConfig reducedMotion="user">
        <TooltipProvider delayDuration={300}>
          <div className="bg-background p-6 text-foreground">
            <Story />
          </div>
          <Toaster position="bottom-right" closeButton />
        </TooltipProvider>
      </MotionConfig>
    ),
    withThemeByClassName({ themes: { light: "", dark: "dark" }, defaultTheme: "light" }),
  ],
};

export default preview;
