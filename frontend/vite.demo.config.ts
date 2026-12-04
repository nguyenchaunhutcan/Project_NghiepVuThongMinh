import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import { localDemoApi } from './demo-server/plugin.ts';

export default defineConfig({
  plugins: [localDemoApi(), react(), {
    name: 'market-demo-only',
    configureServer(server) {
      server.middlewares.use((request, response, next) => {
        if (request.url?.split('?')[0] === '/research.html') {
          response.writeHead(302, { Location: '/' });
          response.end();
          return;
        }
        next();
      });
    },
  }],
  server: {
    host: '127.0.0.1', port: 5173, strictPort: true,
  },
});
