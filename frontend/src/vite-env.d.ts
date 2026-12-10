/// <reference types="vite/client" />
declare module "plotly.js-basic-dist-min";
declare module "react-plotly.js/factory" {
  import type { ComponentType } from "react";
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  export default function createPlotlyComponent(p: unknown): ComponentType<any>;
}
