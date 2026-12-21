import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

const eslintConfig = defineConfig([
  ...nextVitals,
  ...nextTs,
  // Every dialog, menu, picker and hint in Studio is Cliene's own (components/ui): never the browser's.
  {
    files: ["src/**/*.{ts,tsx}"],
    ignores: ["src/components/ui/**"],
    rules: {
      "no-restricted-globals": ["error",
        { name: "confirm", message: "Dùng AlertDialog của Cliene (components/ui/alert-dialog)." },
        { name: "alert", message: "Dùng AlertDialog hoặc thông báo trong thread của Cliene." },
        { name: "prompt", message: "Dùng dialog có ô nhập của Cliene." }],
      "no-restricted-properties": ["error",
        { object: "window", property: "confirm", message: "Dùng AlertDialog của Cliene (components/ui/alert-dialog)." },
        { object: "window", property: "alert", message: "Dùng AlertDialog hoặc thông báo trong thread của Cliene." },
        { object: "window", property: "prompt", message: "Dùng dialog có ô nhập của Cliene." }],
      "no-restricted-syntax": ["error",
        { selector: "JSXOpeningElement[name.name='select']", message: "Dùng Select của Cliene (components/ui/select), không dùng <select> của trình duyệt." },
        { selector: "JSXOpeningElement[name.name='details']", message: "Dùng Disclosure của Cliene (components/ui/disclosure)." },
        { selector: "JSXOpeningElement[name.name='datalist']", message: "Dùng Select / menu của Cliene." },
        { selector: "JSXOpeningElement[name.name=/^[a-z]/][name.name!='iframe'] > JSXAttribute[name.name='title']", message: "Dùng Tip của Cliene (components/ui/tooltip) thay cho tooltip title= của trình duyệt." },
        { selector: "JSXAttribute[name.name='type'][value.value=/^(date|time|datetime-local|month|week|color)$/]", message: "Dùng bộ chọn của Cliene, không dùng bộ chọn sẵn của trình duyệt." }],
    },
  },
  // Override default ignores of eslint-config-next.
  globalIgnores([
    // Default ignores of eslint-config-next:
    ".next/**",
    "out/**",
    "build/**",
    "next-env.d.ts",
  ]),
]);

export default eslintConfig;
