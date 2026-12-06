import { createElement } from 'react';
import { createRoot } from 'react-dom/client';

import { App } from './ui';
import './styles.css';

const container = document.getElementById('root');
if (!container) throw new Error('#root element is missing');

createRoot(container).render(createElement(App));
