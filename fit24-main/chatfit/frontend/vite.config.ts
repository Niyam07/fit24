import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    host: "127.0.0.1",
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        secure: false,
        rewrite: (path) => path.replace(/^\/api/, ''),
        
        // Cookie domain rewriting - removes domain restrictions
        cookieDomainRewrite: {
          '*': ''  // Strip domain from all cookies
        },
        
        // Manual cookie forwarding configuration
        configure: (proxy, _options) => {
          // Log proxy errors
          proxy.on('error', (err, _req, _res) => {
            console.log('❌ Proxy error:', err)
          })
          
          // Forward cookies FROM browser TO backend
          proxy.on('proxyReq', (proxyReq, req, _res) => {
            const cookies = req.headers.cookie
            if (cookies) {
              console.log('🔄 Forwarding cookies to backend:', cookies)
              proxyReq.setHeader('Cookie', cookies)
            } else {
              console.log('⚠️  No cookies to forward')
            }
          })
          
          // Forward Set-Cookie FROM backend TO browser
          proxy.on('proxyRes', (proxyRes, req, _res) => {
            const setCookie = proxyRes.headers['set-cookie']
            if (setCookie) {
              console.log('✅ Received Set-Cookie from backend:', setCookie)
              
              // Rewrite cookies to remove domain restrictions
              const rewritten = setCookie.map(cookie => {
                // Remove any Domain= directives that might block cookie
                const cleaned = cookie
                  .replace(/;\s*Domain=[^;]*/gi, '')
                  .replace(/;\s*domain=[^;]*/gi, '')
                
                return cleaned
              })
              
              proxyRes.headers['set-cookie'] = rewritten
              console.log('🍪 Rewritten cookies for frontend:', rewritten)
            }
          })
        }
      }
    }
  }
})