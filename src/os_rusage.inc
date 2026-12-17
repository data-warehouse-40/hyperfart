  type, bind(c) :: rusage_t
    type(timeval_t) :: ru_utime, ru_stime
    integer(c_long) :: ru_maxrss, ru_ixrss, ru_idrss, ru_isrss
    integer(c_long) :: ru_minflt, ru_majflt, ru_nswap, ru_inblock, ru_oublock
    integer(c_long) :: ru_msgsnd, ru_msgrcv, ru_nsignals, ru_nvcsw, ru_nivcsw
  end type
