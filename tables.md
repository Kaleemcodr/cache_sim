### capacity

| trace                            |   1024 |   2048 |   4096 |   8192 |
|:---------------------------------|-------:|-------:|-------:|-------:|
| matmul_ijk_n32                   |  0.474 |  0.475 |  0.898 |  0.994 |
| matmul_ijk_n64                   |  0.487 |  0.487 |  0.487 |  0.487 |
| matmul_ikj_n32                   |  0.956 |  0.956 |  0.986 |  0.996 |
| matmul_ikj_n64                   |  0.957 |  0.957 |  0.957 |  0.957 |
| search_binary_n2000              |  0.568 |  0.709 |  0.825 |  0.891 |
| search_binary_n8000              |  0.444 |  0.547 |  0.649 |  0.729 |
| search_linear_n2000              |  0.877 |  0.883 |  0.913 |  0.999 |
| search_linear_n8000              |  0.875 |  0.876 |  0.877 |  0.883 |
| traversal_array_n16384           |  0.875 |  0.875 |  0.875 |  0.875 |
| traversal_array_n4096            |  0.875 |  0.875 |  0.875 |  0.875 |
| traversal_list-random_n16384     |  0.501 |  0.502 |  0.504 |  0.508 |
| traversal_list-random_n4096      |  0.504 |  0.51  |  0.517 |  0.531 |
| traversal_list-sequential_n16384 |  0.75  |  0.75  |  0.75  |  0.75  |
| traversal_list-sequential_n4096  |  0.75  |  0.75  |  0.75  |  0.75  |

### blocksize

| trace                            |    16 |    32 |    64 |   128 |
|:---------------------------------|------:|------:|------:|------:|
| matmul_ijk_n32                   | 0.888 | 0.898 | 0.916 | 0.92  |
| matmul_ijk_n64                   | 0.485 | 0.487 | 0.488 | 0.488 |
| matmul_ikj_n32                   | 0.973 | 0.986 | 0.993 | 0.997 |
| matmul_ikj_n64                   | 0.915 | 0.957 | 0.979 | 0.989 |
| search_binary_n2000              | 0.805 | 0.825 | 0.836 | 0.819 |
| search_binary_n8000              | 0.644 | 0.649 | 0.651 | 0.63  |
| search_linear_n2000              | 0.826 | 0.913 | 0.956 | 0.978 |
| search_linear_n8000              | 0.755 | 0.877 | 0.939 | 0.969 |
| traversal_array_n16384           | 0.75  | 0.875 | 0.938 | 0.969 |
| traversal_array_n4096            | 0.75  | 0.875 | 0.938 | 0.969 |
| traversal_list-random_n16384     | 0.5   | 0.504 | 0.506 | 0.507 |
| traversal_list-random_n4096      | 0.5   | 0.517 | 0.524 | 0.526 |
| traversal_list-sequential_n16384 | 0.5   | 0.75  | 0.875 | 0.938 |
| traversal_list-sequential_n4096  | 0.5   | 0.75  | 0.875 | 0.938 |

### assoc

| trace                            |   direct |   2-way |   4-way |   8-way |   full |
|:---------------------------------|---------:|--------:|--------:|--------:|-------:|
| matmul_ijk_n32                   |    0.945 |   0.931 |   0.898 |   0.84  |  0.935 |
| matmul_ijk_n64                   |    0.483 |   0.487 |   0.487 |   0.487 |  0.936 |
| matmul_ikj_n32                   |    0.956 |   0.99  |   0.986 |   0.976 |  0.956 |
| matmul_ikj_n64                   |    0.909 |   0.956 |   0.957 |   0.957 |  0.957 |
| search_binary_n2000              |    0.81  |   0.821 |   0.825 |   0.827 |  0.83  |
| search_binary_n8000              |    0.623 |   0.643 |   0.649 |   0.65  |  0.65  |
| search_linear_n2000              |    0.938 |   0.922 |   0.913 |   0.907 |  0.904 |
| search_linear_n8000              |    0.878 |   0.878 |   0.877 |   0.877 |  0.877 |
| traversal_array_n16384           |    0.875 |   0.875 |   0.875 |   0.875 |  0.875 |
| traversal_array_n4096            |    0.875 |   0.875 |   0.875 |   0.875 |  0.875 |
| traversal_list-random_n16384     |    0.504 |   0.503 |   0.504 |   0.503 |  0.503 |
| traversal_list-random_n4096      |    0.517 |   0.518 |   0.517 |   0.516 |  0.516 |
| traversal_list-sequential_n16384 |    0.75  |   0.75  |   0.75  |   0.75  |  0.75  |
| traversal_list-sequential_n4096  |    0.75  |   0.75  |   0.75  |   0.75  |  0.75  |

### policy

| trace                            |   LRU |   FIFO |   RANDOM |
|:---------------------------------|------:|-------:|---------:|
| matmul_ijk_n32                   | 0.49  |  0.431 |    0.739 |
| matmul_ijk_n64                   | 0.434 |  0.434 |    0.488 |
| matmul_ikj_n32                   | 0.956 |  0.95  |    0.949 |
| matmul_ikj_n64                   | 0.957 |  0.942 |    0.944 |
| search_binary_n2000              | 0.6   |  0.538 |    0.557 |
| search_binary_n8000              | 0.45  |  0.399 |    0.402 |
| search_linear_n2000              | 0.876 |  0.876 |    0.878 |
| search_linear_n8000              | 0.875 |  0.875 |    0.875 |
| traversal_array_n16384           | 0.875 |  0.875 |    0.875 |
| traversal_array_n4096            | 0.875 |  0.875 |    0.875 |
| traversal_list-random_n16384     | 0.501 |  0.501 |    0.501 |
| traversal_list-random_n4096      | 0.504 |  0.504 |    0.504 |
| traversal_list-sequential_n16384 | 0.75  |  0.75  |    0.75  |
| traversal_list-sequential_n4096  | 0.75  |  0.75  |    0.75  |

### policy2

| trace                            |   LRU |   FIFO |   RANDOM |
|:---------------------------------|------:|-------:|---------:|
| matmul_ijk_n32                   | 0.475 |  0.474 |    0.546 |
| matmul_ijk_n64                   | 0.487 |  0.483 |    0.48  |
| matmul_ikj_n32                   | 0.956 |  0.954 |    0.956 |
| matmul_ikj_n64                   | 0.957 |  0.951 |    0.949 |
| search_binary_n2000              | 0.709 |  0.666 |    0.663 |
| search_binary_n8000              | 0.547 |  0.504 |    0.506 |
| search_linear_n2000              | 0.883 |  0.883 |    0.891 |
| search_linear_n8000              | 0.876 |  0.876 |    0.876 |
| traversal_array_n16384           | 0.875 |  0.875 |    0.875 |
| traversal_array_n4096            | 0.875 |  0.875 |    0.875 |
| traversal_list-random_n16384     | 0.502 |  0.502 |    0.502 |
| traversal_list-random_n4096      | 0.51  |  0.51  |    0.508 |
| traversal_list-sequential_n16384 | 0.75  |  0.75  |    0.75  |
| traversal_list-sequential_n4096  | 0.75  |  0.75  |    0.75  |

### policy_avg

| trace                            |   LRU |   FIFO |   RANDOM |
|:---------------------------------|------:|-------:|---------:|
| matmul_ijk_n32                   | 0.724 |  0.712 |    0.753 |
| matmul_ijk_n64                   | 0.522 |  0.513 |    0.548 |
| matmul_ikj_n32                   | 0.973 |  0.971 |    0.972 |
| matmul_ikj_n64                   | 0.959 |  0.954 |    0.954 |
| search_binary_n2000              | 0.749 |  0.722 |    0.727 |
| search_binary_n8000              | 0.592 |  0.557 |    0.561 |
| search_linear_n2000              | 0.923 |  0.923 |    0.93  |
| search_linear_n8000              | 0.885 |  0.885 |    0.888 |
| traversal_array_n16384           | 0.883 |  0.883 |    0.883 |
| traversal_array_n4096            | 0.883 |  0.883 |    0.887 |
| traversal_list-random_n16384     | 0.504 |  0.504 |    0.504 |
| traversal_list-random_n4096      | 0.516 |  0.516 |    0.516 |
| traversal_list-sequential_n16384 | 0.766 |  0.766 |    0.766 |
| traversal_list-sequential_n4096  | 0.766 |  0.766 |    0.766 |

