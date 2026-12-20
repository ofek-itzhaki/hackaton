import tseslint from "typescript-eslint";
import query from "@tanstack/eslint-plugin-query";
export default [
  { ignores: ["src/generated/**", "src/components/ui/**"] },
  ...tseslint.configs.recommended,
  ...query.configs["flat/recommended"],
  {
    files: ["**/*.{js,jsx}"],
    languageOptions: { parserOptions: { ecmaFeatures: { jsx: true } } },
  },
];
