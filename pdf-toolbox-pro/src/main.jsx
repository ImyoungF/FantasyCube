import React from 'react';
import ReactDOM from 'react-dom/client';
import App from './App';
import AuthGate from './components/AuthGate';
import AdminApp from './components/AdminApp';
import './index.css';

const isAdminRoute = window.location.pathname === '/admin' || window.location.pathname.startsWith('/admin/');

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>{isAdminRoute ? <AdminApp /> : <AuthGate><App /></AuthGate>}</React.StrictMode>
);
