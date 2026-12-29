import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.jsx'
import { ToastProvider } from './context/ToastContext.jsx'
import { UploadQueueProvider } from './context/UploadQueueContext.jsx'
import { setupAuthInterceptor } from './services/authInterceptor'
import { checkAndEscapeInAppBrowser } from './utils/inAppBrowserEscape'
import { initFrontendSentry } from './services/sentryService'
import { setupPwaRecoveryAndServiceWorker } from './utils/pwaRecovery'
import AppErrorBoundary from './components/common/AppErrorBoundary.jsx'

// Redireciona navegadores embutidos (Instagram/Facebook no Android) para o Google Chrome nativo
checkAndEscapeInAppBrowser()

// Inicializa o interceptor de requisições para logout automático por expiração de token
setupAuthInterceptor()

// Inicializa o monitoramento Sentry (com túnel anti-firewall e Session Replay) em background
initFrontendSentry()

// Registra o Service Worker sem cache HTTP e ativa auto-recuperação contra tela branca após deploys
setupPwaRecoveryAndServiceWorker()

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <AppErrorBoundary>
      <ToastProvider>
        <UploadQueueProvider>
          <App />
        </UploadQueueProvider>
      </ToastProvider>
    </AppErrorBoundary>
  </StrictMode>,
)
