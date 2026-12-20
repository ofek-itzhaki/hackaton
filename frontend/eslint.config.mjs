import tseslint from "typescript-eslint";
import query from "@tanstack/eslint-plugin-query";

const controls =
  "Use a component from @/components/ui: Button or Pressable, Input, Textarea, NativeSelect. See /ui and DESIGN.md.";
const tokens =
  "Use a size, colour or radius from the theme in src/app/globals.css, not a one-off value. If the design needs a new one, add it there.";
// A class such as w-[13px] or bg-[#fff]. Variants such as aria-[current]: are fine.
const oneOff = "/(^|[\\s:])-?[a-z][a-z0-9-]*-\\[(?!length:inherit)[^\\]]+\\](?!:)/";

export default [
  { ignores: ["src/generated/**", "src/components/blocks/**"] },
  ...tseslint.configs.recommended,
  ...query.configs["flat/recommended"],
  {
    files: ["**/*.{js,jsx}"],
    languageOptions: { parserOptions: { ecmaFeatures: { jsx: true } } },
  },
  {
    // Screens are built from the shared controls, so six people produce one look.
    files: ["src/features/**", "src/app/**"],
    rules: {
      "no-restricted-syntax": [
        "error",
        {
          selector:
            "JSXOpeningElement[name.name=/^(button|input|select|textarea)$/]",
          message: controls,
        },
        {
          // Styling is Tailwind classes. The only stylesheets are the ones the layout loads.
          selector:
            "ImportDeclaration[source.value=/^(?!\\.\\/globals\\.css$).*\\.css$/]",
          message:
            "Style with Tailwind classes. Do not add a stylesheet; see DESIGN.md.",
        },
        {
          selector: `JSXAttribute[name.name='className'] Literal[value=${oneOff}]`,
          message: tokens,
        },
        {
          selector: `JSXAttribute[name.name='className'] TemplateElement[value.raw=${oneOff}]`,
          message: tokens,
        },
      ],
      "no-restricted-imports": [
        "error",
        {
          paths: [
            {
              name: "radix-ui",
              message: "Wrap it in src/components/ui and import that.",
            },
            {
              name: "class-variance-authority",
              message: "Variants belong to a component in src/components/ui.",
            },
          ],
          patterns: [
            {
              group: [
                "@radix-ui/*",
                "@mui/*",
                "@chakra-ui/*",
                "@headlessui/*",
                "@mantine/*",
                "antd",
                "styled-components",
                "@emotion/*",
              ],
              message: "Relay has one set of controls: src/components/ui.",
            },
          ],
        },
      ],
    },
  },
  {
    // The controls themselves are the one place that draws a native element.
    files: ["src/components/ui/**"],
    rules: { "no-restricted-syntax": "off" },
  },
];
