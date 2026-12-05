import { createApp } from "vue";
import "vant/lib/index.css";

import "./styles/lusion.css";
import "./styles/motion.css";
import "./styles/experience.css";
import "./styles/experience-shell.css";
import "./styles/experience-pages.css";
import "./styles/experience-deck.css";
import "./styles/stage-scroll.css";
import App from "./App.vue";
import router from "./router";
import { stageDirective } from "./directives/stage";

const app = createApp(App);
app.directive("stage", stageDirective);
app.use(router).mount("#app");
