import { create } from 'zustand';

const useAuthStore = create((set) => ({
  token: localStorage.getItem('autohotel_token') || null,
  user: JSON.parse(localStorage.getItem('autohotel_user') || 'null'),
  isLoggedIn: !!localStorage.getItem('autohotel_token'),

  login: (token, user) => {
    localStorage.setItem('autohotel_token', token);
    localStorage.setItem('autohotel_user', JSON.stringify(user));
    set({ token, user, isLoggedIn: true });
  },

  logout: () => {
    localStorage.removeItem('autohotel_token');
    localStorage.removeItem('autohotel_user');
    set({ token: null, user: null, isLoggedIn: false });
  },
}));

export default useAuthStore;
