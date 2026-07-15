import { Component } from 'react';
import { Button, Result } from 'antd';

export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }

  render() {
    if (this.state.hasError) {
      return (
        <Result
          status='error'
          title='页面出现错误'
          subTitle={this.state.error?.message || '未知错误'}
          extra={[
            <Button type='primary' key='reload' onClick={() => { this.setState({ hasError: false }); window.location.reload(); }}>
              重新加载
            </Button>,
            <Button key='back' onClick={() => window.location.href = '/'}>返回首页</Button>,
          ]}
        />
      );
    }
    return this.props.children;
  }
}
