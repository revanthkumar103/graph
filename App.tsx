import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

export const ingestDocument = async (file: File) => {
  const formData = new FormData();
  formData.append('file', file);
  const response = await api.post('/api/ingest', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
  return response.data;
};

export const semanticSearch = async (query: string, topK: number = 5) => {
  const response = await api.post('/api/search/semantic', { query, top_k: topK });
  return response.data;
};

export const knowledgeQA = async (query: string) => {
  const response = await api.post('/api/search/qa', { query });
  return response.data;
};

export const getGraphStats = async () => {
  const response = await api.get('/api/graph/stats');
  return response.data;
};

export const getEntityNeighborhood = async (name: string) => {
  const response = await api.get(`/api/graph/entity/${name}`);
  return response.data;
};

export default api;
