import type { PlanType } from '../../types';

export const planTypeLabel: Record<PlanType, string> = {
  deposit_optimization: '提高存款利息',
  payment_recommendation: '刷卡推薦',
  transfer: '跨行轉帳',
  card_payment: '繳卡費',
  reallocation: '用途調整',
};
