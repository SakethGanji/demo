import { identify } from './identify.js';
import { unpack } from './unpack.js';
import { sourcemap } from './sourcemap.js';
import { endpoints } from './endpoints.js';
import { secrets } from './secrets.js';
import { rules } from './rules.js';
import { constants } from './constants.js';
import { libs } from './libs.js';
import { routes } from './routes.js';
import { har, harlist } from './har.js';
import { electron } from './electron.js';
import { templates } from './templates.js';
export const TOOLS = {
  identify, sourcemap, endpoints, secrets, rules, constants, libs, routes, electron, templates,
  unpack: { ...unpack, optional: true }, har: { ...har, optional: true }, harlist: { ...harlist, optional: true },
};
TOOLS.endpoints = { run: (c) => endpoints(c) };
