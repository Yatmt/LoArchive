/** 前端入口：注册 @m3e/web 组件、Pinia 与根组件。 */

import "@fontsource/noto-sans-sc/400.css";
import "@fontsource/noto-sans-sc/500.css";
import "@fontsource/noto-sans-sc/700.css";
import "material-symbols/outlined.css";

import "./m3e";
import "./styles/global.css";

import { createPinia } from "pinia";
import { createApp } from "vue";

import App from "./App.vue";
import { initDevtools } from "./devtools";

const app = createApp(App);
app.use(createPinia());
app.mount("#app");

initDevtools();
