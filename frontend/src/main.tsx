import React from 'react';
import ReactDOM from 'react-dom/client';
import App from './App';
import './index.css';
import './jade.css';
import { AuthProvider } from './context/AuthContext';
import { ToastProvider } from './context/ToastContext';
import { ThemeProvider } from './context/ThemeContext';

// Remove credentials retained by older versions. They are never sent to the server.
try {
  localStorage.removeItem('gemini_api_key');
} catch {
  // Storage can be unavailable in private/restricted browser contexts.
}

ReactDOM.createRoot(document.getElementById('root') as HTMLElement).render(
  <React.StrictMode>
    <ThemeProvider>
      <AuthProvider>
        <ToastProvider>
          <App />
        </ToastProvider>
      </AuthProvider>
    </ThemeProvider>
  </React.StrictMode>
);
